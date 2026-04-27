"""PDF extraction module - text + images with spatial positioning.

Uses PyMuPDF (fitz). For each page we collect:
  - text blocks with their (page, y) position
  - image rects with (page, y) position and a saved PNG on disk

We then interleave text + image markers in reading order and produce a single
"annotated text" that looks like the original PDF, with tokens such as
`[[IMG:assets/fig_xxx.png]]` where images occur. This annotated text is fed
to the LLM so it can keep images aligned with the correct question and
paragraph.
"""
from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

import fitz  # PyMuPDF

from .normalizer import normalize_text


ASSETS_DIR = Path(os.environ.get("ASSETS_DIR", "/app/backend/assets"))
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

MIN_IMAGE_SIDE = 40


@dataclass
class ExtractionResult:
    annotated_text: str
    raw_text: str
    image_files: List[str] = field(default_factory=list)
    page_count: int = 0
    looks_scanned: bool = False


def _save_image(image_bytes: bytes, ext: str = "png") -> str:
    """Save image bytes with a content-hash filename, return relative asset path."""
    digest = hashlib.md5(image_bytes).hexdigest()[:10]
    fname = f"fig_{digest}.{ext}"
    path = ASSETS_DIR / fname
    if not path.exists():
        path.write_bytes(image_bytes)
    return f"assets/{fname}"


def _extract_page_image(doc: fitz.Document, xref: int) -> Tuple[str, bytes] | None:
    """Extract image for xref. Returns (ext, bytes) or None."""
    try:
        info = doc.extract_image(xref)
        ext = info.get("ext", "png")
        data = info.get("image")
        if not data:
            return None
        return ext, data
    except Exception:
        return None


def extract_pdf(pdf_path: str) -> ExtractionResult:
    """Extract text and images from a PDF.

    Returns an ExtractionResult where `annotated_text` contains image markers
    inline with the prose. If no text can be extracted, `looks_scanned=True`
    and the caller should invoke OCR.
    """
    doc = fitz.open(pdf_path)
    total_text_len = 0
    pieces: List[str] = []
    image_files: List[str] = []

    for page_index, page in enumerate(doc):
        page_dict = page.get_text("dict")
        blocks = page_dict.get("blocks", [])
        annotated_blocks: List[Tuple[float, float, str]] = []

        for block in blocks:
            btype = block.get("type", 0)
            bbox = block.get("bbox", [0, 0, 0, 0])
            y, x = bbox[1], bbox[0]

            if btype == 0:  # text
                lines = block.get("lines", [])
                parts = []
                for line in lines:
                    spans = line.get("spans", [])
                    line_text = "".join(span.get("text", "") for span in spans)
                    if line_text.strip():
                        parts.append(line_text)
                text = "\n".join(parts).strip()
                if text:
                    total_text_len += len(text)
                    annotated_blocks.append((y, x, text))

            elif btype == 1:  # image
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                if width < MIN_IMAGE_SIDE or height < MIN_IMAGE_SIDE:
                    continue
                img_data = block.get("image")
                ext = block.get("ext", "png")
                if not img_data:
                    continue
                rel_path = _save_image(img_data, ext)
                image_files.append(rel_path)
                annotated_blocks.append((y, x, f"[[IMG:{rel_path}]]"))

        annotated_blocks.sort(key=lambda t: (round(t[0], 1), round(t[1], 1)))
        page_text = "\n\n".join(b[2] for b in annotated_blocks)

        if page_text:
            pieces.append(page_text)

    page_count = len(doc) if hasattr(doc, "__len__") else 0
    doc.close()

    annotated = "\n\n".join(pieces)
    raw = "\n".join(
        line for line in annotated.splitlines() if not line.strip().startswith("[[IMG:")
    )
    annotated = normalize_text(annotated)
    raw = normalize_text(raw)

    looks_scanned = total_text_len < 100 * max(page_count, 1)

    return ExtractionResult(
        annotated_text=annotated,
        raw_text=raw,
        image_files=image_files,
        page_count=page_count,
        looks_scanned=looks_scanned,
    )


def new_upload_path(original_name: str, uploads_dir: str) -> str:
    """Compose a unique path for a newly uploaded PDF."""
    safe = Path(original_name).stem[:60].replace(" ", "_")
    uid = uuid.uuid4().hex[:8]
    Path(uploads_dir).mkdir(parents=True, exist_ok=True)
    return str(Path(uploads_dir) / f"{safe}_{uid}.pdf")
