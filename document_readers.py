"""Local book readers. Yield section title, passage text and optional PDF page."""

from bisect import bisect_right
from collections import defaultdict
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


def _page_sections(page, bookmarks, inherited):
    """Use unrotated text coordinates. An unresolved section gets no title."""
    titles = {float("-inf"): inherited}
    for title, point in bookmarks:
        if not isinstance(point, pymupdf.Point):
            return [(float("-inf"), title if len(bookmarks) == 1 else "")]
        top = (point * page.derotation_matrix).y
        if top in titles and titles[top] != title:
            title = ""
        titles[top] = title
    return sorted(titles.items())


def _page_paragraphs(page: pymupdf.Page, sections) -> Iterator[tuple[str, str]]:
    """Rejoin nearby aligned blocks when the next line continues a sentence."""
    flags = pymupdf.TEXTFLAGS_BLOCKS | pymupdf.TEXT_DEHYPHENATE
    previous = ""
    previous_heading = ""
    tops = [top for top, _ in sections]
    left = bottom = 0.0
    for x0, y0, _, y1, raw, _, kind in page.get_text("blocks", sort=True, flags=flags):
        text = " ".join(raw.split())
        if kind != 0 or not text:
            continue
        section = bisect_right(tops, y0) - 1
        heading = sections[section][1]
        if section + 1 < len(tops) and tops[section + 1] < y1:
            heading = ""  # A bookmark falls inside this unsplit text block.
        continues = (
            previous
            and previous_heading == heading
            and abs(x0 - left) <= 3
            and -1 <= y0 - bottom <= 10
            and text[0].islower()
            and previous[-1] not in ".!?:"
        )
        if continues:
            previous += " " + text
        else:
            if previous:
                yield previous_heading, previous
            previous = text
        previous_heading = heading
        left, bottom = x0, y1
    if previous:
        yield previous_heading, previous


def _pdf(path: Path) -> Iterator[Passage]:
    # PyMuPDF wraps Windows sharing violations as malformed PDFs. Keep a
    # Python read handle open so an exclusive lock surfaces as an OSError.
    with _PDF_LOCK, path.open("rb"), pymupdf.open(path) as book:
        if not book.is_pdf:
            raise DocumentError("Expected a PDF document.")
        if book.needs_pass:
            raise DocumentError("This PDF requires a password.")
        chapters = defaultdict(list)
        for _, title, page, destination in book.get_toc(simple=False):
            if page > 0:
                chapters[page].append((title.strip(), destination.get("to")))
        heading = ""
        found = False
        for number, page in enumerate(book, start=1):
            sections = _page_sections(page, chapters.get(number, ()), heading)
            for title, text in _page_paragraphs(page, sections):
                found = True
                yield title, text, number
            heading = sections[-1][1]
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
                # python-docx repeats the cell object for each column in a span.
                cells = dict.fromkeys(row.cells)
                text = " | ".join(
                    value for cell in cells if (value := cell.text.strip())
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
    except (DocumentError, OSError):
        raise
    except Exception as exc:
        # File parsers raise many different errors, some containing private text.
        raise DocumentError(
            "Could not read this document. Check its format and contents."
        ) from exc
    if not passages:
        raise DocumentError("No readable paragraphs or tables.")
    return passages
