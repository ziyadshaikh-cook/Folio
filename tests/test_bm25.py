import sqlite3
from contextlib import closing

import pytest

from bm25 import BM25Index
from retrieval import Paragraph


@pytest.fixture
def index():
    rows = [
        Paragraph("guide.pdf", 1, "OR-17", "Collect the telescope.", 31),
        Paragraph("guide.pdf", 2, "OR-71", "Collect the camera.", 32),
        Paragraph("c.txt", 1, "", "the desk"),
        Paragraph("b.txt", 1, "", "the desk"),
        Paragraph("a.txt", 1, "", "the desk"),
    ]
    with closing(BM25Index(rows)) as search:
        yield search


def test_rare_code_heading_and_page(index):
    hits = index.search("the OR-17")
    assert len(hits) == 3
    assert hits[0].paragraph.id == "guide.pdf:001"
    assert hits[0].paragraph.page == 31
    assert hits[0].score > hits[1].score > hits[2].score > 0
    assert hits[1].paragraph.heading == "OR-71"
    assert hits == index.search("17 OR the THE OR-17")


def test_ties_and_file_scope(index):
    hits = index.search("desk")
    assert [hit.paragraph.filename for hit in hits] == ["a.txt", "b.txt", "c.txt"]
    assert (
        index.search("the", filename="guide.pdf")[0].paragraph.filename == "guide.pdf"
    )
    assert index.search("desk", filename="a.txt' OR 1=1 --") == []
    assert index.search("desk", filename="guide.pdf") == []


@pytest.mark.parametrize("query", ["", "  ", "*** : ()", "missing", "guide.pdf"])
def test_no_match(index, query):
    assert index.search(query) == []


def test_fts_operators_are_plain_text(index):
    assert index.search('OR "17"*') == index.search("OR-17")
    assert index.search('NEAR(foo) NOT "camera') == index.search("camera")
    assert index.search("OR") == index.search("or")
    assert len(index.search("OR")) == 2


def test_repeat_occurrences_and_unicode():
    passages = [
        Paragraph("a", 1, "", "café sky sky"),
        Paragraph("b", 1, "", "café café sky"),
    ]
    with closing(BM25Index(passages)) as index:
        assert index.search("CAFÉ")[0].paragraph == passages[1]
        assert index.search("cafe") == []
    with closing(BM25Index([])) as empty:
        assert empty.search("sky") == []


def test_failed_build_closes_private_database(monkeypatch):
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA query_only = ON")
    monkeypatch.setattr(sqlite3, "connect", lambda *args, **kwargs: db)
    with pytest.raises(sqlite3.OperationalError):
        BM25Index([])
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        db.execute("SELECT 1")
