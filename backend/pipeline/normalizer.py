"""Text normalization utilities for cleaned question text."""
import re
import unicodedata


LIGATURE_MAP = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u00a0": " ",
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
}


def normalize_text(text: str) -> str:
    """Collapse whitespace, fix ligatures, preserve accented chars."""
    if not text:
        return ""

    text = unicodedata.normalize("NFC", text)

    for bad, good in LIGATURE_MAP.items():
        text = text.replace(bad, good)

    text = re.sub(r"[\u200b-\u200f\ufeff]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    # Collapse more than 2 newlines into 2
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def normalize_inline(text: str) -> str:
    """Single-line normalize: drop newlines, collapse spaces."""
    text = normalize_text(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
