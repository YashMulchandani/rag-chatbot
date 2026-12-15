"""Turn uploaded files into plain text, page by page."""
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown"}


class ExtractionError(Exception):
    pass


@dataclass
class Page:
    number: int | None  # 1-based page number for PDFs, None for plain text
    text: str


def extract_pages(path: str | Path) -> list[Page]:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(f"Unsupported file type '{ext}'. Upload PDF, TXT or Markdown.")

    if ext == ".pdf":
        try:
            reader = PdfReader(str(path))
        except Exception as exc:  # pypdf raises several error types
            raise ExtractionError(f"Could not read PDF: {exc}") from exc
        if reader.is_encrypted:
            raise ExtractionError("This PDF is password-protected.")
        pages = [Page(i + 1, _clean(p.extract_text() or "")) for i, p in enumerate(reader.pages)]
    else:
        raw = path.read_bytes()
        for encoding in ("utf-8", "utf-16", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        pages = [Page(None, _clean(text))]

    pages = [p for p in pages if p.text.strip()]
    if not pages:
        raise ExtractionError(
            "No text found. Scanned PDFs need OCR before they can be searched."
        )
    return pages


def _clean(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    # Collapse runs of 3+ blank lines into a single paragraph break.
    cleaned, blank = [], 0
    for line in lines:
        blank = blank + 1 if not line.strip() else 0
        if blank <= 1:
            cleaned.append(line)
    return "\n".join(cleaned).strip()
