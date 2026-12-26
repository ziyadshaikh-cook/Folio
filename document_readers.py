"""Local book readers. Yield section title, passage text and optional PDF page."""

from collections.abc import Iterator
from pathlib import Path
from threading import Lock
from zipfile import ZipFile

import pymupdf
from docx import Document
from docx.table import Table

Passage = tuple[str, str, int | None]
_PDF_LOCK = Lock()  # Serialize native reader calls across Streamlit sessions.
MAX_DOCX_EXPANDED = 128 * 1024 * 1024


class DocumentError(ValueError):
    """A short error safe to display without document content or local paths."""


def _page_paragraphs(page: pymupdf.Page) -> Iterator[str]:
    """Rejoin nearby aligned blocks when the next line continues a sentence."""
    flags = pymupdf.TEXTFLAGS_BLOCKS | pymupdf.TEXT_DEHYPHENATE
    previous = ""
    left = bottom = 0.0
    for x0, y0, _, y1, raw, _, kind in page.get_text("blocks", sort=True, flags=flags):
        text = " ".join(raw.split())
        if kind != 0 or not text:
            continue
        continues = (
            previous
            and abs(x0 - left) <= 3
            and -1 <= y0 - bottom <= 10
            and text[0].islower()
            and previous[-1] not in ".!?:"
        )
        if continues:
            previous += " " + text
        else:
            if previous:
                yield previous
            previous = text
        left, bottom = x0, y1
    if previous:
        yield previous


def _pdf(path: Path) -> Iterator[Passage]:
    with _PDF_LOCK, pymupdf.open(path) as book:
        if not book.is_pdf:
            raise DocumentError("Expected a PDF document.")
        if book.needs_pass:
            raise DocumentError("This PDF requires a password.")
        chapters = {
            page: title.strip() for _, title, page in book.get_toc() if page > 0
        }
        heading = ""
        found = False
        for number, page in enumerate(book, start=1):
            heading = chapters.get(number, heading)
            for text in _page_paragraphs(page):
                found = True
                yield heading, text, number
        if not found:
            raise DocumentError("No searchable text. Scanned pages need OCR first.")


def _docx(path: Path) -> Iterator[Passage]:
    # Ask Word's reader to open the same checked file, never extract ZIP paths.
    with path.open("rb") as source:
        with ZipFile(source) as archive:
            if sum(info.file_size for info in archive.infolist()) > MAX_DOCX_EXPANDED:
                raise DocumentError("Unpacked Word document exceeds 128 MiB.")
        source.seek(0)
        document = Document(source)

    heading = ""
    for item in document.iter_inner_content():
        if isinstance(item, Table):
            for row in item.rows:
                text = " | ".join(
                    cell.text.strip() for cell in row.cells if cell.text.strip()
                )
                if text:
                    yield heading, text, None
        elif text := item.text.strip():
            style = item.style.name if item.style else ""
            if style == "Title" or style.startswith("Heading "):
                heading = text
            else:
                yield heading, text, None


def read_book(path: Path) -> list[Passage]:
    """Finish reading before publishing any passages from a damaged file."""
    reader = _pdf if path.suffix.lower() == ".pdf" else _docx
    try:
        passages = list(reader(path))
    except DocumentError:
        raise
    except Exception as exc:
        # File parsers raise many different errors, some containing private text.
        raise DocumentError(
            "Could not read this document. Check its format and contents."
        ) from exc
    if not passages:
        raise DocumentError("No readable paragraphs or tables.")
    return passages
