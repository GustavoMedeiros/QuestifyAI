from __future__ import annotations

import json
import os
import re
import uuid

import fitz  # PyMuPDF
import base64
def pdf_to_images_base64(pdf_path: str, max_pages: int = 5):
    doc = fitz.open(pdf_path)
    images = []

    for i, page in enumerate(doc):
        if i >= max_pages:
            break

        pix = page.get_pixmap()
        img_bytes = pix.tobytes("png")
        b64 = base64.b64encode(img_bytes).decode("utf-8")

        images.append(b64)

    return images


from pathlib import Path
from typing import Any, Dict, List, Optional

from openai import OpenAI
client = OpenAI()

from .normalizer import normalize_inline, normalize_text


# --------------------------------------------------------------------------- #
# Regex fallback parser
# --------------------------------------------------------------------------- #

QUESTION_RE = re.compile(
    r"(?im)^\s*(?:quest[ãa]o|question)\s*[:\-]?\s*(\d+)\b(?!\s*[:\-]?\s*[A-Ea-e]\s*$)"
)
ALTERNATIVE_RE = re.compile(r"(?m)^\s*\(?([A-Ea-e])\s*[\)\.\-]\s+(.+)$")
ANSWER_RE = re.compile(
    r"(?i)gabarito\s*(?:da\s*quest[ãa]o)?\s*\d*\s*[:\-]?\s*([A-Ea-e])"
)
IMAGE_MARKER_RE = re.compile(r"\[\[IMG:([^\]]+)\]\]")


def _qid() -> str:
    return "q" + uuid.uuid4().hex[:7]


import logging as _logging
_log = _logging.getLogger("pdfq.parser")


def _split_statement_with_images(text: str) -> List[Dict[str, str]]:
    """Turn a block of text containing [[IMG:path]] markers into statement items."""
    items: List[Dict[str, str]] = []
    last = 0
    for m in IMAGE_MARKER_RE.finditer(text):
        before = text[last:m.start()].strip()
        if before:
            for paragraph in re.split(r"\n\s*\n", before):
                paragraph = normalize_inline(paragraph)
                if paragraph:
                    items.append({"type": "text", "value": paragraph})
        items.append({"type": "image", "value": m.group(1).strip()})
        last = m.end()

    tail = text[last:].strip()
    if tail:
        for paragraph in re.split(r"\n\s*\n", tail):
            paragraph = normalize_inline(paragraph)
            if paragraph:
                items.append({"type": "text", "value": paragraph})
    return items


def regex_parse_questions(annotated_text: str) -> List[Dict[str, Any]]:
    """Best-effort parser that works without an LLM."""
    matches = list(QUESTION_RE.finditer(annotated_text))
    if not matches:
        return []

    global_answers: Dict[int, str] = {}
    for m in re.finditer(
        r"(?i)\bquest[ãa]o\s*(\d+)\s*[:\-]?[^A-Ea-e]{0,20}([A-Ea-e])\b",
        annotated_text,
    ):
        try:
            global_answers[int(m.group(1))] = m.group(2).upper()
        except ValueError:
            pass

    questions: List[Dict[str, Any]] = []
    for i, m in enumerate(matches):
        qnum = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(annotated_text)
        chunk = annotated_text[start:end].strip()

        alt_match = ALTERNATIVE_RE.search(chunk)
        if alt_match:
            statement_raw = chunk[: alt_match.start()].strip()
            alts_raw = chunk[alt_match.start():]
        else:
            statement_raw = chunk
            alts_raw = ""

        alternatives: List[Dict[str, str]] = []
        alt_iter = list(ALTERNATIVE_RE.finditer(alts_raw))
        for j, am in enumerate(alt_iter):
            key = am.group(1).upper()
            a_start = am.end() - len(am.group(2))
            a_end = alt_iter[j + 1].start() if j + 1 < len(alt_iter) else len(alts_raw)
            raw_text = alts_raw[a_start:a_end]
            # Strip in-line gabarito from last option
            raw_text = ANSWER_RE.sub("", raw_text)
            alternatives.append({"key": key, "text": normalize_inline(raw_text)})

        answer: Optional[str] = global_answers.get(qnum)
        if not answer:
            am = ANSWER_RE.search(chunk)
            if am:
                answer = am.group(1).upper()

        statement = _split_statement_with_images(statement_raw)
        if not statement and not alternatives:
            continue

        questions.append({
            "qid": _qid(),
            "number": qnum,
            "type": "objective" if alternatives else "discursive",
            "statement": statement,
            "alternatives": alternatives,
            "answer": answer,
        })

    return questions


# --------------------------------------------------------------------------- #
# LLM parser
# --------------------------------------------------------------------------- #

SYSTEM_PROMPT = """You are an expert educational-content parser.
You receive (a) the original Brazilian-Portuguese exam PDF file, and (b) a pre-extracted
annotated text from that PDF where inline image references appear as tokens
like [[IMG:assets/fig_xxxx.png]].

Your job: return a JSON ARRAY of questions found in the PDF. Each question MUST follow
this exact schema:

{
  "number": <int>,                // question number as in the document
  "type": "objective" | "discursive",
  "statement": [                  // ordered paragraphs / images of the question stem
    { "type": "text",  "value": "..." },
    { "type": "image", "value": "assets/fig_xxxx.png" }
  ],
  "alternatives": [               // empty array if discursive
    { "key": "A", "text": "..." },
    { "key": "B", "text": "..." },
    { "key": "C", "text": "..." },
    { "key": "D", "text": "..." },
    { "key": "E", "text": "..." }
  ],
  "answer": "A" | "B" | "C" | "D" | "E" | null
}

STRICT RULES:
- Output ONLY a valid JSON array. No markdown, no commentary, no code fences.
- Preserve accents and Portuguese punctuation exactly.
- Fix OCR-style artifacts (hyphen line breaks, stray newlines) but NEVER rephrase.
- Use ONLY the [[IMG:...]] paths from the annotated text; do NOT invent filenames.
- Place each image inside the question whose statement it belongs to, in reading order.
- Keep alternatives in the order A, B, C, D, E (skip missing ones; do not renumber).
- If a gabarito / answer key section is present, fill the "answer" field for each question.
- If no answer is provided for a question, use null.
- Do not include page numbers, headers, footers, copyright, or instructions outside the questions.
"""


def _extract_json_array(raw: str) -> List[Dict[str, Any]]:
    """Best-effort JSON array extraction from an LLM response."""
    if not raw:
        return []
    raw = raw.strip()

    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "questions" in data:
            return data["questions"]
    except json.JSONDecodeError:
        pass

    start = raw.find("[")
    end = raw.rfind("]")
    if start != -1 and end > start:
        try:
            data = json.loads(raw[start:end + 1])
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            return []
    return []

async def llm_parse_questions(
    pdf_path: str,
    annotated_text: str,
    session_id: str,
) -> List[Dict[str, Any]]:

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return []

    try:
        images = pdf_to_images_base64(pdf_path)

        content = []

        content.append({
            "type": "text",
            "text": f"""
Você receberá um PDF (como imagens) e o texto extraído.

TEXTO EXTRAÍDO:
{annotated_text[:80000]}

Retorne APENAS JSON conforme especificado.
"""
        })

        for img in images:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img}"
                }
            })

        response = client.chat.completions.create(
            model="gpt-4o",
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": content
                }
            ]
        )

        raw = response.choices[0].message.content or ""

    except Exception as exc:
        print("❌ Erro OpenAI:", exc)
        return []

    items = _extract_json_array(raw)

    cleaned: List[Dict[str, Any]] = []

    for item in items:
        if not isinstance(item, dict):
            continue

        statement = item.get("statement") or []
        norm_statement = []

        for part in statement:
            if not isinstance(part, dict):
                continue

            t = part.get("type")
            v = part.get("value", "")

            if t == "text" and v:
                norm_statement.append({
                    "type": "text",
                    "value": normalize_inline(v)
                })

            elif t == "image" and v:
                norm_statement.append({
                    "type": "image",
                    "value": v.strip()
                })

        alternatives = []

        for alt in item.get("alternatives") or []:
            if not isinstance(alt, dict):
                continue

            key = str(alt.get("key", "")).strip().upper()
            text = normalize_inline(str(alt.get("text", "")))

            if key and text:
                alternatives.append({
                    "key": key,
                    "text": text
                })

        answer = item.get("answer")

        if isinstance(answer, str):
            answer = answer.strip().upper()
            if answer not in {"A", "B", "C", "D", "E"}:
                answer = None

        qtype = item.get("type") or (
            "objective" if alternatives else "discursive"
        )

        cleaned.append({
            "qid": _qid(),
            "number": int(item.get("number") or len(cleaned) + 1),
            "type": qtype,
            "statement": norm_statement,
            "alternatives": alternatives,
            "answer": answer,
        })

    return cleaned

async def parse_questions(
    pdf_path: str,
    annotated_text: str,
    session_id: str,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """Run the full parsing pipeline. Returns dict with questions + method used."""
    if use_llm and os.environ.get("GEMINI_API_KEY"):
        try:
            questions = await llm_parse_questions(pdf_path, annotated_text, session_id)
            if questions:
                return {"questions": questions, "method": "llm"}
        except Exception as exc:
            import traceback
            print(f"[parser] LLM parsing failed: {exc}")
            traceback.print_exc()

    fallback = regex_parse_questions(annotated_text)
    return {"questions": fallback, "method": "regex"}