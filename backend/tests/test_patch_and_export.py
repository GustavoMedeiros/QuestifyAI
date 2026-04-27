"""PATCH and export endpoint tests for iteration 2.

Covers:
  - PATCH /api/extractions/{id} with question_updates (partial per-qid)
  - PATCH /api/extractions/{id} with questions (full replace)
  - PATCH 400 on empty body, 404 on unknown id
  - GET /api/extractions/{id}/export?format=json | anki | moodle
  - GET export invalid format -> 400
  - Anki & Moodle image URLs must NOT have duplicated /api/assets/assets/
"""
from __future__ import annotations

import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
SAMPLE_PDF = Path("/tmp/sample_prova.pdf")
MAKE_SCRIPT = Path("/tmp/make_sample.py")


@pytest.fixture(scope="session", autouse=True)
def _ensure_sample_pdf():
    if not SAMPLE_PDF.exists() and MAKE_SCRIPT.exists():
        subprocess.run(["python3", str(MAKE_SCRIPT)], check=True)
    if not SAMPLE_PDF.exists():
        try:
            import fitz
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
    return requests.Session()


@pytest.fixture(scope="module")
def extraction(api):
    """Try to reuse an existing extraction; otherwise create a fresh one."""
    r = api.get(f"{BASE_URL}/api/extractions", timeout=30)
    assert r.status_code == 200
    items = r.json()
    done = [i for i in items if i.get("status") == "done" and i.get("question_count", 0) >= 1]
    if done:
        detail = api.get(f"{BASE_URL}/api/extractions/{done[0]['id']}", timeout=30).json()
        if detail.get("questions"):
            yield detail
            return
    # Fallback: create new
    with SAMPLE_PDF.open("rb") as fh:
        files = {"file": ("sample_prova.pdf", fh, "application/pdf")}
        data = {"subject": "TEST_Quimica", "use_llm": "false"}
        r = api.post(f"{BASE_URL}/api/extractions", files=files, data=data, timeout=180)
    assert r.status_code == 200, r.text[:300]
    created = r.json()
    yield created
    try:
        api.delete(f"{BASE_URL}/api/extractions/{created['id']}", timeout=30)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# PATCH endpoint
# --------------------------------------------------------------------------- #
class TestPatchExtraction:
    def test_patch_question_update_single_field(self, api, extraction):
        """question_updates should update only the specified field of a question."""
        ext_id = extraction["id"]
        q0 = extraction["questions"][0]
        qid = q0["qid"]
        new_answer = "A" if q0.get("answer") != "A" else "B"
        original_alts = q0.get("alternatives")

        r = api.patch(
            f"{BASE_URL}/api/extractions/{ext_id}",
            json={"question_updates": [{"qid": qid, "answer": new_answer}]},
            timeout=30,
        )
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        # Must return full extraction
        assert body["id"] == ext_id
        assert "questions" in body
        target = next(q for q in body["questions"] if q["qid"] == qid)
        assert target["answer"] == new_answer
        # Other fields preserved
        assert target["alternatives"] == original_alts

        # Verify persistence via GET
        g = api.get(f"{BASE_URL}/api/extractions/{ext_id}", timeout=30).json()
        target2 = next(q for q in g["questions"] if q["qid"] == qid)
        assert target2["answer"] == new_answer

    def test_patch_full_replace_questions(self, api, extraction):
        ext_id = extraction["id"]
        new_list = [{
            "qid": "q_TEST_1",
            "number": 99,
            "type": "objective",
            "statement": [{"type": "text", "value": "2+2=?"}],
            "alternatives": [
                {"key": "A", "text": "3"},
                {"key": "B", "text": "4"},
            ],
            "answer": "B",
        }]
        r = api.patch(
            f"{BASE_URL}/api/extractions/{ext_id}",
            json={"questions": new_list},
            timeout=30,
        )
        assert r.status_code == 200, r.text[:300]
        body = r.json()
        assert len(body["questions"]) == 1
        assert body["questions"][0]["qid"] == "q_TEST_1"
        assert body["questions"][0]["answer"] == "B"
        # Persistence
        g = api.get(f"{BASE_URL}/api/extractions/{ext_id}", timeout=30).json()
        assert len(g["questions"]) == 1
        assert g["questions"][0]["qid"] == "q_TEST_1"

    def test_patch_empty_body_returns_400(self, api, extraction):
        ext_id = extraction["id"]
        r = api.patch(
            f"{BASE_URL}/api/extractions/{ext_id}",
            json={},
            timeout=30,
        )
        assert r.status_code == 400

    def test_patch_unknown_id_returns_404(self, api):
        r = api.patch(
            f"{BASE_URL}/api/extractions/ex_does_not_exist_xyz",
            json={"question_updates": [{"qid": "q1", "answer": "A"}]},
            timeout=30,
        )
        assert r.status_code == 404


# --------------------------------------------------------------------------- #
# Export endpoint
# --------------------------------------------------------------------------- #
class TestExport:
    def test_export_json(self, api, extraction):
        ext_id = extraction["id"]
        r = api.get(f"{BASE_URL}/api/extractions/{ext_id}/export?format=json", timeout=30)
        assert r.status_code == 200
        assert "application/json" in r.headers.get("Content-Type", "")
        cd = r.headers.get("Content-Disposition", "")
        assert "attachment" in cd.lower()
        assert f"{ext_id}.json" in cd
        body = r.json()
        assert isinstance(body, list)

    def test_export_anki(self, api, extraction):
        ext_id = extraction["id"]
        r = api.get(f"{BASE_URL}/api/extractions/{ext_id}/export?format=anki", timeout=30)
        assert r.status_code == 200
        ct = r.headers.get("Content-Type", "")
        assert "text/tab-separated-values" in ct
        cd = r.headers.get("Content-Disposition", "")
        assert "attachment" in cd.lower()
        assert f"{ext_id}.tsv" in cd
        text = r.text
        lines = [ln for ln in text.split("\n") if ln.strip()]
        assert lines, "empty TSV output"
        header = lines[0].split("\t")
        assert header == ["Front", "Back", "Tags"], header
        # one row per question
        # (rows can contain embedded newlines; count via column sniff)
        # We just assert there is at least 1 data row
        assert len(lines) >= 2

        # No duplicated assets path
        assert "/api/assets/assets/" not in text

    def test_export_moodle(self, api, extraction):
        ext_id = extraction["id"]
        r = api.get(f"{BASE_URL}/api/extractions/{ext_id}/export?format=moodle", timeout=30)
        assert r.status_code == 200
        ct = r.headers.get("Content-Type", "")
        assert "application/xml" in ct
        xml_text = r.text
        assert "/api/assets/assets/" not in xml_text
        # Well-formed XML
        root = ET.fromstring(xml_text)
        assert root.tag == "quiz"
        # At least one multichoice question present (if any alts)
        questions = root.findall("question")
        assert questions, "no <question> found in Moodle XML"
        # If there is at least one multichoice with an answer, fraction=100 should appear
        has_mc = any(q.get("type") == "multichoice" for q in questions)
        if has_mc:
            # Check answer fraction attribute format
            for q in questions:
                if q.get("type") != "multichoice":
                    continue
                answers = q.findall("answer")
                fractions = [a.get("fraction") for a in answers]
                # All fractions must be "0" or "100"
                for f in fractions:
                    assert f in {"0", "100"}, f

    def test_export_invalid_format(self, api, extraction):
        ext_id = extraction["id"]
        r = api.get(f"{BASE_URL}/api/extractions/{ext_id}/export?format=invalid", timeout=30)
        assert r.status_code == 400

    def test_export_unknown_id_returns_404(self, api):
        r = api.get(
            f"{BASE_URL}/api/extractions/ex_does_not_exist_xyz/export?format=json",
            timeout=30,
        )
        assert r.status_code == 404


# --------------------------------------------------------------------------- #
# Image URL rewriting edge case — inject an image statement, export, check URLs
# --------------------------------------------------------------------------- #
class TestImageUrlRewriting:
    def test_no_duplicated_assets_prefix(self, api):
        """Create a fresh extraction with an image statement via PATCH, then
        export Anki & Moodle and confirm image URLs don't contain
        '/api/assets/assets/'."""
        with SAMPLE_PDF.open("rb") as fh:
            files = {"file": ("sample_prova.pdf", fh, "application/pdf")}
            data = {"subject": "TEST_img", "use_llm": "false"}
            r = api.post(f"{BASE_URL}/api/extractions", files=files, data=data, timeout=180)
        assert r.status_code == 200
        ext_id = r.json()["id"]
        try:
            # Inject image-bearing question via PATCH full replace
            patch = {
                "questions": [{
                    "qid": "q_img_TEST",
                    "number": 1,
                    "type": "objective",
                    "statement": [
                        {"type": "text", "value": "Veja a figura"},
                        {"type": "image", "value": "assets/fig_example.png"},
                    ],
                    "alternatives": [
                        {"key": "A", "text": "um"},
                        {"key": "B", "text": "dois"},
                    ],
                    "answer": "A",
                }]
            }
            rp = api.patch(
                f"{BASE_URL}/api/extractions/{ext_id}",
                json=patch,
                timeout=30,
            )
            assert rp.status_code == 200, rp.text[:300]

            for fmt in ("anki", "moodle"):
                rr = api.get(
                    f"{BASE_URL}/api/extractions/{ext_id}/export?format={fmt}",
                    timeout=30,
                )
                assert rr.status_code == 200
                txt = rr.text
                assert "/api/assets/assets/" not in txt, f"{fmt} has duplicated assets prefix"
                # The image must still be referenced under /api/assets/
                assert "/api/assets/" in txt, f"{fmt} missing /api/assets/ prefix: {txt[:400]}"
                assert "fig_example.png" in txt
        finally:
            try:
                api.delete(f"{BASE_URL}/api/extractions/{ext_id}", timeout=30)
            except Exception:
                pass
