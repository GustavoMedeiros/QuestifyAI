"""Exporters for parsed questions: JSON, Anki CSV, Moodle XML.

All exporters receive the SAME shape: a list of question dicts as stored in
Mongo (qid, subject, topic, year, difficulty, type, statement, alternatives,
answer). The `statement` is a list of {type, value} where type is
"text" | "image" and image values look like "assets/fig_xxx.png".

For Anki / Moodle we need HTML-friendly strings; this module renders each
question stem to HTML (images become <img> tags that can be resolved relative
to the export host) and writes the appropriate container format.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _img_src(value: str, image_base: Optional[str]) -> str:
    if not value:
        return ""
    if re.match(r"^https?://", value):
        return value
    clean = value.lstrip("/")
    if image_base and image_base.rstrip("/").endswith("/assets") and clean.startswith("assets/"):
        clean = clean[len("assets/") :]
    if image_base:
        return f"{image_base.rstrip('/')}/{clean}"
    return clean


def statement_to_html(statement: List[Dict[str, str]], image_base: Optional[str] = None) -> str:
    parts = []
    for item in statement or []:
        t = item.get("type")
        v = item.get("value", "")
        if t == "text":
            parts.append(f"<p>{xml_escape(v)}</p>")
        elif t == "image":
            parts.append(
                f'<p><img src="{xml_escape(_img_src(v, image_base))}" alt="figura"/></p>'
            )
    return "\n".join(parts)


def statement_to_plain(statement: List[Dict[str, str]]) -> str:
    """Plain-text version with [IMG:path] placeholders for non-HTML formats."""
    parts = []
    for item in statement or []:
        t = item.get("type")
        v = item.get("value", "")
        if t == "text":
            parts.append(v)
        elif t == "image":
            parts.append(f"[IMG:{v}]")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# Anki CSV / TSV
# --------------------------------------------------------------------------- #
def to_anki_tsv(questions: List[Dict[str, Any]], image_base: Optional[str] = None) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter="\t", quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    writer.writerow(["Front", "Back", "Tags"])
    for q in questions:
        stem = statement_to_html(q.get("statement") or [], image_base)
        alts = q.get("alternatives") or []
        alt_html = "".join(
            f'<div><b>{xml_escape(a.get("key",""))})</b> {xml_escape(a.get("text",""))}</div>'
            for a in alts
        )
        front = f"{stem}<hr/>{alt_html}"

        ans_key = q.get("answer")
        ans_text = ""
        if ans_key:
            for a in alts:
                if a.get("key") == ans_key:
                    ans_text = a.get("text", "")
                    break
            back = f"<b>Gabarito: {xml_escape(ans_key)}</b><br/>{xml_escape(ans_text)}"
        else:
            back = "<i>Sem gabarito informado</i>"

        tags = "_".join(
            str(t).replace(" ", "-") for t in
            [q.get("subject"), q.get("topic"), q.get("difficulty"), q.get("year")]
            if t
        ) or "sem_tag"
        writer.writerow([front, back, tags])
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# Moodle XML (Question Bank format)
# --------------------------------------------------------------------------- #
def to_moodle_xml(questions: List[Dict[str, Any]], image_base: Optional[str] = None) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>', "<quiz>"]
    for idx, q in enumerate(questions, start=1):
        number = q.get("number") or idx
        subject = q.get("subject") or ""
        topic = q.get("topic") or ""
        name = f"Questão {number}" + (f" - {subject}" if subject else "")
        stem_html = statement_to_html(q.get("statement") or [], image_base)
        alts = q.get("alternatives") or []
        answer = q.get("answer")

        category_bits = [b for b in [subject, topic] if b]
        if category_bits:
            out.append("<question type=\"category\">")
            out.append("  <category>")
            out.append(f"    <text>$course$/{xml_escape('/'.join(category_bits))}</text>")
            out.append("  </category>")
            out.append("</question>")

        if alts:
            out.append('<question type="multichoice">')
            out.append(f"  <name><text>{xml_escape(name)}</text></name>")
            out.append(f'  <questiontext format="html"><text><![CDATA[{stem_html}]]></text></questiontext>')
            out.append("  <defaultgrade>1.0</defaultgrade>")
            out.append("  <single>true</single>")
            out.append("  <shuffleanswers>true</shuffleanswers>")
            out.append("  <answernumbering>ABCDE</answernumbering>")
            for a in alts:
                key = a.get("key", "")
                text = a.get("text", "")
                fraction = "100" if (answer and key == answer) else "0"
                out.append(f'  <answer fraction="{fraction}" format="html">')
                out.append(f"    <text><![CDATA[<p>{xml_escape(text)}</p>]]></text>")
                out.append("    <feedback><text></text></feedback>")
                out.append("  </answer>")
            out.append("</question>")
        else:
            out.append('<question type="essay">')
            out.append(f"  <name><text>{xml_escape(name)}</text></name>")
            out.append(f'  <questiontext format="html"><text><![CDATA[{stem_html}]]></text></questiontext>')
            out.append("  <defaultgrade>1.0</defaultgrade>")
            out.append("  <responseformat>editor</responseformat>")
            out.append("</question>")
    out.append("</quiz>")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Dispatcher
# --------------------------------------------------------------------------- #
EXPORTERS = {
    "anki": ("text/tab-separated-values; charset=utf-8", ".tsv", to_anki_tsv),
    "moodle": ("application/xml; charset=utf-8", ".xml", to_moodle_xml),
}


def export_questions(questions: List[Dict[str, Any]], fmt: str, image_base: Optional[str] = None):
    """Return (content_bytes, content_type, suggested_extension)."""
    fmt = (fmt or "").lower()
    if fmt not in EXPORTERS:
        raise ValueError(f"Unknown export format: {fmt}")
    content_type, ext, fn = EXPORTERS[fmt]
    content = fn(questions, image_base)
    return content.encode("utf-8"), content_type, ext
