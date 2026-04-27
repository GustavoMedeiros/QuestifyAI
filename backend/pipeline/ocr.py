"""OCR fallback for scanned PDFs using Tesseract (pt + eng)."""
from __future__ import annotations

import io

import fitz  # PyMuPDF
import pytesseract
from PIL import Image

from .normalizer import normalize_text


def ocr_pdf(pdf_path: str, lang: str = "por+eng", dpi: int = 200) -> str:
    """Render each page to an image and OCR it. Returns normalized text."""
    doc = fitz.open(pdf_path)
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)

    parts = []
    for page in doc:
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text = pytesseract.image_to_string(img, lang=lang)
        if text.strip():
            parts.append(text)

    doc.close()
    return normalize_text("\n\n".join(parts))
