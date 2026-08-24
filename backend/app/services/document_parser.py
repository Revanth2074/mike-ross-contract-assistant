"""
Ingestion node's core logic (SEQ step 1 of the graph). Parses an uploaded
contract into discrete sections so extraction + risk-flagging can fan out
in parallel per section, instead of one giant blob.

Handles: PDF (via PyMuPDF/fitz), DOCX-as-plaintext fallback, and raw .txt.
Section boundaries are detected heuristically from numbered/ALL-CAPS
headings, which is what actually varies across "inconsistently formatted
contract PDFs" per the problem statement's key challenge #1.
"""
import re
from dataclasses import dataclass
from typing import List

import fitz  # PyMuPDF

# Matches common contract heading styles:
#   "1. Definitions", "Section 3: Termination", "ARTICLE IV - PAYMENT",
#   "TERMINATION", "10.2 Notice Period"
_HEADING_RE = re.compile(
    r"^[ \t]*("
    r"(?:ARTICLE|SECTION|CLAUSE)\s+[IVXLCDM\d]+[\.\:\-\s].{0,60}|"
    r"\d{1,2}(?:\.\d{1,2})*\.?\s+[A-Z][A-Za-z /&,\-]{2,60}|"
    r"[A-Z][A-Z /&,\-]{4,60}"
    r")\s*$",
    re.MULTILINE,
)

MIN_SECTION_CHARS = 120
MAX_CONTRACT_CHARS = 120_000  # hard cap so a single pathological upload can't blow the LLM budget


@dataclass
class ParsedSection:
    index: int
    ref: str
    text: str


def extract_text_from_pdf(file_bytes: bytes) -> str:
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = [page.get_text("text") for page in doc]
    doc.close()
    return "\n".join(pages)


def extract_text(filename: str, file_bytes: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    # .txt or anything else we can't specially parse: decode as text
    return file_bytes.decode("utf-8", errors="ignore")


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_sections(raw_text: str) -> List[ParsedSection]:
    """Splits on detected heading lines. Falls back to fixed-size chunking
    for contracts with no detectable headings (scanned/plain-text dumps)."""
    text = _clean(raw_text)[:MAX_CONTRACT_CHARS]

    matches = list(_HEADING_RE.finditer(text))
    sections: List[ParsedSection] = []

    if len(matches) >= 2:
        for i, m in enumerate(matches):
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            chunk = text[start:end].strip()
            ref = m.group(0).strip()[:80] or f"Section {i+1}"
            if len(chunk) < MIN_SECTION_CHARS and sections:
                # Too short to stand alone (e.g. a one-sentence Governing Law
                # clause) — fold it into the previous section rather than
                # silently dropping its text, so no clause ever disappears.
                prev = sections[-1]
                sections[-1] = ParsedSection(
                    index=prev.index, ref=prev.ref, text=f"{prev.text}\n\n{ref}\n{chunk}"
                )
            else:
                sections.append(ParsedSection(index=len(sections), ref=ref, text=chunk))

    if not sections:
        # No reliable headings found — chunk by size so we still get
        # multiple parallel units instead of one giant section.
        chunk_size = 4000
        for i in range(0, len(text), chunk_size):
            chunk = text[i : i + chunk_size].strip()
            if len(chunk) < MIN_SECTION_CHARS:
                continue
            sections.append(ParsedSection(index=len(sections), ref=f"Block {len(sections)+1}", text=chunk))

    return sections
