"""Local, deterministic paragraph retrieval for Folio."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "notes"
PRIVATE = ROOT / "private_notes"
TOP_K = 3
TOKEN = re.compile(r"[^\W_]+")
HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*)|$)")


@dataclass(frozen=True)
class Paragraph:
    filename: str
    number: int
    heading: str
    text: str
    page: int | None = None

    @property
    def id(self) -> str:
        return f"{self.filename}:{self.number:03d}"


@dataclass(frozen=True)
class Hit:
    paragraph: Paragraph
    score: int


def words(text: str) -> set[str]:
    return {word.lower() for word in TOKEN.findall(text)}


def parse(filename: str, text: str) -> Iterator[Paragraph]:
    """Flush at a blank line, a new heading or the end of the file."""
    heading = ""
    lines: list[str] = []
    number = 0
    for line in [*text.splitlines(), ""]:
        match = HEADING.match(line)
        if not match and line.strip():
            lines.append(line)
            continue
        if lines:
            number += 1
            yield Paragraph(filename, number, heading, "\n".join(lines))
            lines.clear()
        if match:
            heading = re.sub(r"\s+#+\s*$", "", match[1] or "").strip()


def note_files(folder: Path) -> Iterator[Path]:
    """List supported files without following links or indexing Word lock files."""
    if folder.is_symlink() or folder.is_junction():
        raise ValueError("Choose a local folder without links.")
    extensions = {".txt", ".md"}
    if folder != DEMO:
        extensions.update({".pdf", ".docx"})
    for file in sorted(folder.iterdir(), key=lambda path: path.name):
        if file.suffix.lower() not in extensions or file.name.startswith("~$"):
            continue
        if file.is_symlink() or file.is_junction() or not file.is_file():
            continue
        yield file


def read_note(file: Path) -> list[Paragraph]:
    if file.suffix.lower() in {".md", ".txt"}:
        return list(parse(file.name, file.read_text(encoding="utf-8-sig")))

    # Keep the text-only demo and evaluator independent of document libraries.
    from document_readers import read_book

    return [
        Paragraph(file.name, number, heading, text, page)
        for number, (heading, text, page) in enumerate(read_book(file), start=1)
    ]


def load_notes(folder: Path, *, warnings: list[str] | None = None) -> list[Paragraph]:
    """Fail strictly for evaluation. The app can collect per-file warnings instead."""
    paragraphs = []
    for file in note_files(folder):
        try:
            paragraphs.extend(read_note(file))
        except (OSError, ValueError) as exc:
            if warnings is None:
                raise
            if isinstance(exc, UnicodeDecodeError):
                reason = "Save the file as UTF-8."
            elif isinstance(exc, OSError):
                reason = "Check file access."
            else:
                reason = str(exc)
            warnings.append(f"Skipped {file.name}. {reason}")
    return paragraphs


class Index:
    def __init__(self, paragraphs: Iterable[Paragraph]):
        self.paragraphs = {p.id: p for p in paragraphs}
        self.postings: dict[str, set[str]] = defaultdict(set)
        for pid, paragraph in self.paragraphs.items():
            for word in words(paragraph.heading) | words(paragraph.text):
                self.postings[word].add(pid)

    def search(
        self, query: str, method: str = "keyword", *, filename: str | None = None
    ) -> list[Hit]:
        terms = words(query)
        if not terms:
            return []

        scores: Counter[str] = Counter()
        if method == "keyword":
            for term in terms:
                scores.update(self.postings.get(term, ()))
        elif method == "phrase":
            phrase = query.strip().lower()
            for pid, paragraph in self.paragraphs.items():
                if (
                    phrase in paragraph.heading.lower()
                    or phrase in paragraph.text.lower()
                ):
                    scores[pid] = 1
        else:
            raise ValueError("Unknown search method")

        candidates = (
            pid
            for pid in scores
            if filename is None or self.paragraphs[pid].filename == filename
        )
        ranked = sorted(candidates, key=lambda pid: (-scores[pid], pid))
        return [Hit(self.paragraphs[pid], scores[pid]) for pid in ranked[:TOP_K]]
