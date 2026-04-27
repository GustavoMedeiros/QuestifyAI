"""PDF -> structured questions JSON API.

Routes (all /api prefixed except /assets static mount):
  POST   /api/extractions                  upload PDF + metadata -> queue background pipeline
  GET    /api/extractions                  list all extractions (history)
  GET    /api/extractions/{extraction_id}  fetch one with questions (poll for status)
  PATCH  /api/extractions/{extraction_id}  edit questions
  DELETE /api/extractions/{extraction_id}  remove
  GET    /api/extractions/{extraction_id}/export?format=...  export to JSON|anki|moodle
  GET    /api/health                       liveness probe
  /api/assets/...                          extracted images
"""
from __future__ import annotations

from dotenv import load_dotenv
load_dotenv()

import os
print("🔌 Conectando no Mongo...")
print(os.getenv("MONGO_URL"))

import asyncio
import json
import logging

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

from pipeline.extractor import extract_pdf, new_upload_path
from pipeline.exporters import export_questions
from pipeline.ocr import ocr_pdf
from pipeline.parser import parse_questions


ROOT_DIR = Path(__file__).parent

ASSETS_DIR = Path(os.environ.get("ASSETS_DIR", str(ROOT_DIR / "assets")))
UPLOADS_DIR = Path(os.environ.get("UPLOADS_DIR", str(ROOT_DIR / "uploads")))
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- #
# Mongo
# --------------------------------------------------------------------------- #
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)

print("✅ Mongo conectado:", mongo_url)

db = client[os.environ["DB_NAME"]]
extractions_col = db["extractions"]


# --------------------------------------------------------------------------- #
# Logging
# --------------------------------------------------------------------------- #
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("pdfq")


# --------------------------------------------------------------------------- #
# Schemas
# --------------------------------------------------------------------------- #
class StatementItem(BaseModel):
    type: str
    value: str


class Alternative(BaseModel):
    key: str
    text: str


class Question(BaseModel):
    qid: str
    number: Optional[int] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    year: Optional[int] = None
    difficulty: Optional[str] = None
    type: str = "objective"
    statement: List[StatementItem] = Field(default_factory=list)
    alternatives: List[Alternative] = Field(default_factory=list)
    answer: Optional[str] = None


class QuestionUpdate(BaseModel):
    """Partial question payload used by PATCH. All fields optional except qid."""
    qid: str
    number: Optional[int] = None
    type: Optional[str] = None
    statement: Optional[List[StatementItem]] = None
    alternatives: Optional[List[Alternative]] = None
    answer: Optional[str] = None


class ExtractionPatch(BaseModel):
    """Body for PATCH /api/extractions/{id}. Either pass full `questions` to
    replace the entire list, or `question_updates` to apply per-qid edits."""
    questions: Optional[List[Question]] = None
    question_updates: Optional[List[QuestionUpdate]] = None


class ExtractionSummary(BaseModel):
    id: str
    filename: str
    subject: Optional[str] = None
    topic: Optional[str] = None
    year: Optional[int] = None
    difficulty: Optional[str] = None
    source: Optional[str] = None
    question_count: int = 0
    method: Optional[str] = None
    status: str = "done"
    created_at: str
    error: Optional[str] = None


class ExtractionDetail(ExtractionSummary):
    questions: List[Question] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _enrich(question: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "qid": question.get("qid") or f"q{uuid.uuid4().hex[:7]}",
        "number": question.get("number"),
        "subject": meta.get("subject"),
        "topic": meta.get("topic"),
        "year": meta.get("year"),
        "difficulty": meta.get("difficulty"),
        "type": question.get("type") or "objective",
        "statement": question.get("statement") or [],
        "alternatives": question.get("alternatives") or [],
        "answer": question.get("answer"),
    }


def _summary_fields(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": doc["id"],
        "filename": doc.get("filename", ""),
        "subject": doc.get("subject"),
        "topic": doc.get("topic"),
        "year": doc.get("year"),
        "difficulty": doc.get("difficulty"),
        "source": doc.get("source"),
        "question_count": len(doc.get("questions") or []),
        "method": doc.get("method"),
        "status": doc.get("status", "done"),
        "created_at": doc.get("created_at"),
        "error": doc.get("error"),
    }


# --------------------------------------------------------------------------- #
# App
# --------------------------------------------------------------------------- #
app = FastAPI(title="PDF -> Questions JSON")
api_router = APIRouter(prefix="/api")

@app.get("/api/test-db")
async def test_db():
    await db["test"].insert_one({"ok": True})
    return {"status": "inserted"}


@api_router.get("/health")
async def health():
    return {"status": "ok", "time": _now_iso()}


@api_router.post("/extractions")
async def create_extraction(
    file: UploadFile = File(...),
    subject: Optional[str] = Form(None),
    topic: Optional[str] = Form(None),
    difficulty: Optional[str] = Form(None),
    year: Optional[int] = Form(None),
    source: Optional[str] = Form(None),
    use_llm: bool = Form(True),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")
    if file.content_type and file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=400, detail=f"Invalid content-type: {file.content_type}")

    pdf_path = new_upload_path(file.filename, str(UPLOADS_DIR))
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 25 MB)")
    Path(pdf_path).write_bytes(content)

    extraction_id = f"ex{uuid.uuid4().hex[:10]}"
    meta = {
        "subject": subject,
        "topic": topic,
        "year": year,
        "difficulty": difficulty,
        "source": source,
    }

    initial_doc = {
        "id": extraction_id,
        "filename": file.filename,
        **meta,
        "method": None,
        "status": "processing",
        "error": None,
        "questions": [],
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    await extractions_col.insert_one(initial_doc.copy())

    logger.info(
        "[%s] queued background extraction (%s, %d bytes)",
        extraction_id, file.filename, len(content),
    )

    asyncio.create_task(_run_extraction_pipeline(
        extraction_id=extraction_id,
        pdf_path=pdf_path,
        meta=meta,
        use_llm=use_llm,
    ))

    return {
        **_summary_fields(initial_doc),
        "questions": [],
    }


async def _run_extraction_pipeline(
    *,
    extraction_id: str,
    pdf_path: str,
    meta: Dict[str, Any],
    use_llm: bool,
):
    """Heavy lifting: extract -> (OCR fallback) -> parse -> persist."""
    logger.info("[%s] starting extraction from %s", extraction_id, pdf_path)
    try:
        result = await asyncio.to_thread(extract_pdf, pdf_path)
        annotated = result.annotated_text

        if result.looks_scanned or len(result.raw_text) < 50:
            logger.info("[%s] falling back to OCR", extraction_id)
            ocr_text = await asyncio.to_thread(ocr_pdf, pdf_path)
            if ocr_text:
                annotated = ocr_text

        parsed = await parse_questions(
            pdf_path=pdf_path,
            annotated_text=annotated,
            session_id=extraction_id,
            use_llm=use_llm,
        )
        questions = [_enrich(q, meta) for q in parsed["questions"]]
        method = parsed["method"]
        status = "done" if questions else "empty"
        error = None
    except Exception as exc:
        logger.exception("[%s] extraction failed", extraction_id)
        questions = []
        method = None
        status = "error"
        error = str(exc)

    await extractions_col.update_one(
        {"id": extraction_id},
        {"$set": {
            "questions": questions,
            "method": method,
            "status": status,
            "error": error,
            "updated_at": _now_iso(),
        }},
    )
    logger.info(
        "[%s] extraction finished status=%s questions=%d method=%s",
        extraction_id, status, len(questions), method,
    )


@api_router.get("/extractions", response_model=List[ExtractionSummary])
async def list_extractions():
    cursor = extractions_col.aggregate([
        {"$sort": {"created_at": -1}},
        {"$limit": 500},
        {
            "$project": {
                "_id": 0,
                "id": 1,
                "filename": 1,
                "subject": 1,
                "topic": 1,
                "year": 1,
                "difficulty": 1,
                "source": 1,
                "method": 1,
                "status": 1,
                "error": 1,
                "created_at": 1,
                "question_count": {"$size": {"$ifNull": ["$questions", []]}},
            }
        },
    ])
    return await cursor.to_list(500)


@api_router.get("/extractions/{extraction_id}", response_model=ExtractionDetail)
async def get_extraction(extraction_id: str):
    doc = await extractions_col.find_one({"id": extraction_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Extraction not found")
    return {
        **_summary_fields(doc),
        "questions": doc.get("questions") or [],
    }


@api_router.delete("/extractions/{extraction_id}")
async def delete_extraction(extraction_id: str):
    doc = await extractions_col.find_one({"id": extraction_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Extraction not found")

    for pdf_file in UPLOADS_DIR.glob(f"*_{extraction_id[-8:]}*.pdf"):
        try:
            pdf_file.unlink(missing_ok=True)
        except OSError:
            pass

    await extractions_col.delete_one({"id": extraction_id})
    return {"deleted": True, "id": extraction_id}


@api_router.get("/extractions/{extraction_id}/download")
async def download_extraction(extraction_id: str):
    doc = await extractions_col.find_one({"id": extraction_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Extraction not found")
    payload = doc.get("questions") or []
    return JSONResponse(
        content=payload,
        headers={
            "Content-Disposition": f'attachment; filename="{extraction_id}.json"'
        },
    )


@api_router.patch("/extractions/{extraction_id}", response_model=ExtractionDetail)
async def update_extraction(extraction_id: str, patch: ExtractionPatch):
    doc = await extractions_col.find_one({"id": extraction_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Extraction not found")

    current: List[Dict[str, Any]] = doc.get("questions") or []

    if patch.questions is not None:
        new_questions = [q.model_dump() for q in patch.questions]
    elif patch.question_updates:
        by_qid = {q.get("qid"): q for q in current}
        for upd in patch.question_updates:
            if upd.qid not in by_qid:
                continue
            target = by_qid[upd.qid]
            payload = upd.model_dump(exclude_unset=True, exclude_none=False)
            for key, value in payload.items():
                if key == "qid":
                    continue
                target[key] = value
        new_questions = list(by_qid.values())
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either `questions` (full replace) or `question_updates`.",
        )

    await extractions_col.update_one(
        {"id": extraction_id},
        {"$set": {"questions": new_questions, "updated_at": _now_iso()}},
    )

    refreshed = await extractions_col.find_one({"id": extraction_id}, {"_id": 0})
    return {
        **_summary_fields(refreshed),
        "questions": refreshed.get("questions") or [],
    }


@api_router.get("/extractions/{extraction_id}/export")
async def export_extraction(extraction_id: str, format: str, request: Request):
    doc = await extractions_col.find_one({"id": extraction_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Extraction not found")

    questions = doc.get("questions") or []
    fmt = format.lower()

    if fmt == "json":
        return JSONResponse(
            content=questions,
            headers={
                "Content-Disposition": f'attachment; filename="{extraction_id}.json"'
            },
        )

    base_url = str(request.base_url).rstrip("/")
    image_base = f"{base_url}/api/assets"

    try:
        content, content_type, ext = export_questions(questions, fmt, image_base)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{extraction_id}{ext}"'
        },
    )


app.include_router(api_router)

app.mount("/api/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()