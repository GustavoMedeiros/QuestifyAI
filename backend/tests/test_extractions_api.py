"""End-to-end tests for the PDF -> Questions JSON API.

Covers:
  - Health endpoint
  - POST /api/extractions multipart upload (PDF + metadata)
  - GET /api/extractions list (sorted desc, question_count populated)
  - GET /api/extractions/{id} detail
  - GET /api/extractions/{id}/download (Content-Disposition attachment)
  - DELETE /api/extractions/{id} (and 404 after deletion)
  - 400 on non-PDF upload
  - 404 for unknown id
"""
from __future__ import annotations

import io
import os
import subprocess
from pathlib import Path

import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
SAMPLE_PDF = Path("/tmp/sample_prova.pdf")
MAKE_SCRIPT = Path("/tmp/make_sample.py")


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session", autouse=True)
def _ensure_sample_pdf():
    """Make sure /tmp/sample_prova.pdf exists; build it if missing."""
    if not SAMPLE_PDF.exists() and MAKE_SCRIPT.exists():
        subprocess.run(["python3", str(MAKE_SCRIPT)], check=True)
    if not SAMPLE_PDF.exists():
        # Last-resort minimal PDF with 2 questions
        try:
            import fitz  # PyMuPDF
        except Exception:
            pytest.skip("Sample PDF missing and PyMuPDF unavailable")
        doc = fitz.open()
        page = doc.new_page()
        body = (
            "QUESTÃO 1\nQual é o símbolo do oxigênio?\n"
            "A) H\nB) O\nC) N\nD) C\nE) S\n\n"
            "QUESTÃO 2\nQual a fórmula da água?\n"
            "A) H2\nB) O2\nC) H2O\nD) CO2\nE) NH3\n\n"
            "Gabarito: 1 B; 2 C\n"
        )
        page.insert_text((50, 60), body, fontsize=11)
        doc.save(str(SAMPLE_PDF))
        doc.close()


@pytest.fixture(scope="session")
def api():
    s = requests.Session()
    return s


@pytest.fixture(scope="session")
def created_extraction(api):
    """POST /api/extractions once and reuse the id across tests."""
    with SAMPLE_PDF.open("rb") as fh:
        files = {"file": ("sample_prova.pdf", fh, "application/pdf")}
        data = {
            "subject": "Quimica",
            "topic": "Atomistica",
            "difficulty": "easy",
            "year": "2023",
            "source": "TEST_pytest",
            "use_llm": "true",
        }
        r = api.post(f"{BASE_URL}/api/extractions", files=files, data=data, timeout=180)
    assert r.status_code == 200, f"create failed: {r.status_code} {r.text[:300]}"
    payload = r.json()
    yield payload
    # Teardown: best-effort delete
    try:
        api.delete(f"{BASE_URL}/api/extractions/{payload['id']}", timeout=30)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Health
# --------------------------------------------------------------------------- #
class TestHealth:
    def test_health_ok(self, api):
        r = api.get(f"{BASE_URL}/api/health", timeout=10)
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert "time" in body and isinstance(body["time"], str)


# --------------------------------------------------------------------------- #
# Extraction creation + payload schema
# --------------------------------------------------------------------------- #
class TestCreateExtraction:
    def test_response_envelope(self, created_extraction):
        d = created_extraction
        for key in (
            "id", "filename", "subject", "topic", "year", "difficulty",
            "source", "question_count", "method", "status", "created_at",
            "questions",
        ):
            assert key in d, f"missing key in response: {key}"
        assert d["filename"] == "sample_prova.pdf"
        assert d["subject"] == "Quimica"
        assert d["topic"] == "Atomistica"
        assert d["difficulty"] == "easy"
        assert d["year"] == 2023
        assert d["source"] == "TEST_pytest"
        assert d["status"] in {"done", "empty", "error"}, d["status"]
        # Method may be 'llm' or 'regex' depending on Gemini availability
        assert d["method"] in {"llm", "regex", None}, d["method"]

    def test_question_count_min_2(self, created_extraction):
        d = created_extraction
        assert d["status"] == "done", f"status={d['status']} error={d.get('error')}"
        assert d["question_count"] >= 2, (
            f"expected >=2 questions, got {d['question_count']} "
            f"(method={d.get('method')})"
        )
        assert len(d["questions"]) == d["question_count"]

    def test_question_schema(self, created_extraction):
        for q in created_extraction["questions"]:
            assert "qid" in q and isinstance(q["qid"], str) and q["qid"]
            # statement is array of {type, value}
            assert isinstance(q["statement"], list)
            for item in q["statement"]:
                assert item["type"] in {"text", "image"}
                assert isinstance(item["value"], str)
            # alternatives keys constrained to A-E
            assert isinstance(q["alternatives"], list)
            keys = [a["key"] for a in q["alternatives"]]
            for k in keys:
                assert k in {"A", "B", "C", "D", "E"}, k
            # answer constrained
            assert q["answer"] in {None, "A", "B", "C", "D", "E"}
            # metadata propagated from form
            assert q["subject"] == "Quimica"
            assert q["topic"] == "Atomistica"
            assert q["year"] == 2023
            assert q["difficulty"] == "easy"
            assert q["type"] in {"objective", "discursive"}

    def test_at_least_one_objective_with_alternatives(self, created_extraction):
        objs = [
            q for q in created_extraction["questions"]
            if q["type"] == "objective" and len(q["alternatives"]) >= 2
        ]
        assert objs, "expected at least one objective question with alternatives parsed"


# --------------------------------------------------------------------------- #
# History list
# --------------------------------------------------------------------------- #
class TestListExtractions:
    def test_list_contains_created(self, api, created_extraction):
        r = api.get(f"{BASE_URL}/api/extractions", timeout=30)
        assert r.status_code == 200
        items = r.json()
        assert isinstance(items, list)
        ids = [i["id"] for i in items]
        assert created_extraction["id"] in ids

    def test_list_sorted_desc(self, api):
        r = api.get(f"{BASE_URL}/api/extractions", timeout=30)
        assert r.status_code == 200
        items = r.json()
        if len(items) >= 2:
            stamps = [i["created_at"] for i in items if i.get("created_at")]
            assert stamps == sorted(stamps, reverse=True), "list not sorted desc"

    def test_list_has_question_count(self, api, created_extraction):
        r = api.get(f"{BASE_URL}/api/extractions", timeout=30)
        items = r.json()
        match = next(i for i in items if i["id"] == created_extraction["id"])
        assert match["question_count"] == created_extraction["question_count"]
        assert "_id" not in match  # mongo ObjectId must not leak


# --------------------------------------------------------------------------- #
# Detail / download
# --------------------------------------------------------------------------- #
class TestDetailAndDownload:
    def test_get_detail(self, api, created_extraction):
        r = api.get(
            f"{BASE_URL}/api/extractions/{created_extraction['id']}", timeout=30
        )
        assert r.status_code == 200
        d = r.json()
        assert d["id"] == created_extraction["id"]
        assert len(d["questions"]) == created_extraction["question_count"]
        assert "_id" not in d

    def test_get_detail_404(self, api):
        r = api.get(f"{BASE_URL}/api/extractions/ex_does_not_exist_xyz", timeout=30)
        assert r.status_code == 404

    def test_download_attachment(self, api, created_extraction):
        r = api.get(
            f"{BASE_URL}/api/extractions/{created_extraction['id']}/download",
            timeout=30,
        )
        assert r.status_code == 200
        cd = r.headers.get("Content-Disposition", "")
        assert "attachment" in cd.lower()
        assert created_extraction["id"] in cd
        body = r.json()
        # Download must be ARRAY of questions only
        assert isinstance(body, list)
        assert len(body) == created_extraction["question_count"]
        if body:
            assert "qid" in body[0]
            assert "alternatives" in body[0]


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
class TestValidation:
    def test_non_pdf_returns_400(self, api):
        files = {"file": ("not_a_pdf.txt", io.BytesIO(b"hello"), "text/plain")}
        r = api.post(f"{BASE_URL}/api/extractions", files=files, data={}, timeout=30)
        assert r.status_code == 400


# --------------------------------------------------------------------------- #
# Delete
# --------------------------------------------------------------------------- #
class TestDelete:
    def test_delete_then_404(self, api):
        # Create a fresh extraction we can delete without breaking other tests
        with SAMPLE_PDF.open("rb") as fh:
            files = {"file": ("sample_prova.pdf", fh, "application/pdf")}
            data = {"subject": "Quimica", "use_llm": "false"}  # regex only -> faster
            r = api.post(
                f"{BASE_URL}/api/extractions", files=files, data=data, timeout=120
            )
        assert r.status_code == 200, r.text[:300]
        ext_id = r.json()["id"]

        r = api.delete(f"{BASE_URL}/api/extractions/{ext_id}", timeout=30)
        assert r.status_code == 200
        body = r.json()
        assert body.get("deleted") is True
        assert body.get("id") == ext_id

        r = api.get(f"{BASE_URL}/api/extractions/{ext_id}", timeout=30)
        assert r.status_code == 404

        # Double-delete -> 404
        r = api.delete(f"{BASE_URL}/api/extractions/{ext_id}", timeout=30)
        assert r.status_code == 404


# --------------------------------------------------------------------------- #
# Static assets mount
# --------------------------------------------------------------------------- #
class TestStaticAssets:
    def test_assets_mount_responds_internally(self):
        # The /assets mount is on the backend (port 8001). Externally the
        # kubernetes ingress only proxies /api/* to the backend, so /assets/*
        # public URLs hit the frontend SPA. We therefore verify the mount
        # locally where the backend is actually addressable.
        r = requests.get("http://localhost:8001/assets/__unlikely_filename__.png", timeout=15)
        assert r.status_code == 404
