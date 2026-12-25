from pathlib import Path

import pytest

from retrieval import Paragraph, load_notes, parse, words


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
