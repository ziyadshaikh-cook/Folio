from pathlib import Path

import pytest

from retrieval import Index, Paragraph, load_notes, parse, words


def test_boundaries_and_original_text():
    raw = "Preface\n# First\nA **bold**\nline.\n \nOne more.\n### Next ###\nLast."
    assert list(parse("guide.md", raw)) == [
        Paragraph("guide.md", 1, "", "Preface"),
        Paragraph("guide.md", 2, "First", "A **bold**\nline."),
        Paragraph("guide.md", 3, "First", "One more."),
        Paragraph("guide.md", 4, "Next", "Last."),
    ]


def test_read_only_flat_folder_and_stable_ids(tmp_path):
    doc = tmp_path / "z.TXT"
    doc.write_bytes(b"\xef\xbb\xbf## Desk\r\nA note.")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "secret.md").write_text("outside")
    (tmp_path / "key.json").write_text("outside")
    (tmp_path / "blank.md").write_text("# Heading\n\n")
    before = load_notes(tmp_path)
    assert before == [Paragraph("z.TXT", 1, "Desk", "A note.")]
    (tmp_path / "a.md").write_text("Earlier")
    assert [p.id for p in load_notes(tmp_path)] == ["a.md:001", "z.TXT:001"]
    assert doc.read_bytes() == b"\xef\xbb\xbf## Desk\r\nA note."


def test_link_exclusion(tmp_path, monkeypatch):
    (tmp_path / "link.txt").write_text("unwanted")
    monkeypatch.setattr(Path, "is_symlink", lambda path: path.name == "link.txt")
    assert not load_notes(tmp_path)
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == tmp_path)
    with pytest.raises(ValueError):
        load_notes(tmp_path)


def test_invalid_utf8(tmp_path):
    (tmp_path / "bad.txt").write_bytes(b"\xff")
    with pytest.raises(UnicodeDecodeError):
        load_notes(tmp_path)


def test_unicode_and_distinct_words():
    assert words("CAFÉ, café 42! side-by_side") == {"café", "42", "side", "by"}


@pytest.fixture
def index():
    return Index(
        [
            Paragraph("z.txt", 1, "Green", "Apple apple pie."),
            Paragraph("a.md", 4, "", "Apple"),
            Paragraph("a.md", 2, "Apple", "Pie"),
            Paragraph("a.md", 3, "", "Apple"),
            Paragraph("a.md", 1, "", "Red apple"),
        ]
    )


def test_counts_distinct_terms_including_heading_and_breaks_ties(index):
    hits = index.search("APPLE apple, pie PIE green")
    assert [(hit.paragraph.id, hit.score) for hit in hits] == [
        ("z.txt:001", 3),
        ("a.md:002", 2),
        ("a.md:001", 1),
    ]
    assert [h.paragraph.id for h in index.search("apple")] == [
        "a.md:001",
        "a.md:002",
        "a.md:003",
    ]


@pytest.mark.parametrize("query", ["", "  ", "???", "missing"])
@pytest.mark.parametrize("method", ["keyword", "phrase"])
def test_no_zero_scores(index, query, method):
    assert not index.search(query, method)


def test_literal_substring_in_single_field(index):
    assert [h.score for h in index.search(" APPLE PIE. ", "phrase")] == [1]
    assert len(index.search("apple", "phrase")) == 3
    assert index.search("green", "phrase")[0].paragraph.filename == "z.txt"
    assert not index.search("green apple", "phrase")
    assert not index.search("apple.*pie", "phrase")
    with pytest.raises(ValueError):
        index.search("apple", "other")


@pytest.mark.parametrize("method", ["keyword", "phrase"])
def test_scoped_search_does_not_visit_unrelated_passages(method):
    index = Index(
        [Paragraph("mine", 1, "", "apple"), Paragraph("other", 1, "", "apple")]
    )

    class ScopedAccess(dict):
        def __getitem__(self, pid):
            assert pid.startswith("mine:")
            return super().__getitem__(pid)

        def items(self):
            pytest.fail("Scoped search scanned the whole collection")

    index.paragraphs = ScopedAccess(index.paragraphs)
    assert [
        h.paragraph.filename for h in index.search("apple", method, filename="mine")
    ] == ["mine"]
