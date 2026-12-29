"""Generated fixtures only. Never use personal documents in automated tests."""

import pymupdf
import pytest
from docx import Document
from streamlit.testing.v1 import AppTest

import retrieval
from retrieval import Index, load_notes


def make_pdf(path, *, locked=False, blank=False):
    with pymupdf.open() as book:
        book.new_page()
        page = book.new_page()
        if not blank:
            page.insert_text((60, 70), "Silver maples\nturn orange in autumn.")
            page.insert_text((60, 170), "Keep a journal.")
            book.set_toc([[1, "Tree guide", 2]])
            book.new_page().insert_text((60, 70), "New leaves emerge.")
        options = {}
        if locked:
            options = {"encryption": pymupdf.PDF_ENCRYPT_AES_256, "user_pw": "fixture"}
        book.save(path, **options)


def test_pdf_pages_and_sections(tmp_path):
    path = tmp_path / "Trees.PDF"
    make_pdf(path)
    data = path.read_bytes()
    notes = load_notes(tmp_path)
    assert [note.page for note in notes] == [2, 2, 3]
    assert [note.id for note in notes] == [
        "Trees.PDF:001",
        "Trees.PDF:002",
        "Trees.PDF:003",
    ]
    assert notes[2].heading == "Tree guide"
    assert notes[0].text == "Silver maples turn orange in autumn."
    index = Index(notes)
    assert index.search("maples maples guide")[0].score == 2
    assert index.search("maples turn", "phrase")[0].paragraph.page == 2
    assert not index.search("journal. new leaves", "phrase")
    assert notes == load_notes(tmp_path) and path.read_bytes() == data


@pytest.mark.parametrize(
    "method", ["Keywords", "BM25", "Embeddings", "Combined", "Literal phrase"]
)
def test_result_context_stays_on_page_and_in_file(
    tmp_path, monkeypatch, tied_embeddings, method
):
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    with pymupdf.open() as book:
        page = book.new_page()
        for y, text in [(70, "Oak start"), (170, "Oak middle"), (270, "Oak end")]:
            page.insert_text((60, y), text)
        book.new_page().insert_text((60, 70), "Different page")
        book.save(tmp_path / "Trees.pdf")
    (tmp_path / "other.md").write_text("Different file\n\nPrivate", encoding="utf8")
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.selectbox[0].select("My notes").run()
    app.selectbox[1].select("Trees.pdf").run()
    app.segmented_control[0].set_value(method)
    app.text_input[0].set_value("Oak")
    app.button(key="submit_search").click().run()
    assert not app.exception
    assert len(app.expander) == 3
    assert [e.label for e in app.expander] == [
        "Next paragraph · Result 1",
        "Surrounding paragraphs · Result 2",
        "Previous paragraph · Result 3",
    ]
    assert [[item.value for item in box.text] for box in app.expander] == [
        ["Oak middle"],
        ["Oak start", "Oak end"],
        ["Oak middle"],
    ]
    assert [item.value for item in app.expander[1].caption] == [
        "Previous paragraph · ¶ 001",
        "Next paragraph · ¶ 003",
    ]
    assert all(not box.proto.expanded for box in app.expander)


def test_no_context_control_for_single_paragraph_page(tmp_path, monkeypatch):
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    make_pdf(tmp_path / "Trees.pdf")
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.selectbox[0].select("My notes").run()
    app.text_input[0].set_value("emerge")
    app.button(key="submit_search").click().run()
    assert not app.exception and not app.expander
    assert any("Page 3" in item.proto.body for item in app.get("html"))


def test_pdf_continuation_and_separate_columns(tmp_path):
    with pymupdf.open() as book:
        page = book.new_page()
        page.insert_text((60, 70), "The traveler crossed")
        page.insert_text((60, 87), "the old bridge.")
        page.insert_text((330, 105), "Independent column")
        book.save(tmp_path / "columns.pdf")
    rows = load_notes(tmp_path)
    assert [p.text for p in rows] == [
        "The traveler crossed the old bridge.",
        "Independent column",
    ]
    assert rows[0].heading == ""


@pytest.mark.parametrize("rotation", [0, 90])
def test_same_page_bookmarks_apply_only_to_their_sections(tmp_path, rotation):
    with pymupdf.open() as book:
        page = book.new_page()
        for y, text in [
            (50, "Preface."),
            (90, "Apples grow in orchards."),
            (430, "Whales live at sea."),
        ]:
            page.insert_text((60, y), text)
        book.new_page().insert_text((60, 70), "Dolphins surface.")
        book.set_toc([[1, "Fruit", 1, 72], [1, "Marine mammals", 1, 400]])
        book[0].set_rotation(rotation)
        book.save(tmp_path / "chapters.pdf")
    rows = load_notes(tmp_path)
    assert [p.heading for p in rows] == [
        "",
        "Fruit",
        "Marine mammals",
        "Marine mammals",
    ]
    assert [h.paragraph for h in Index(rows).search("marine mammals")] == rows[2:]


def test_coincident_pdf_bookmarks_do_not_guess_a_section(tmp_path):
    with pymupdf.open() as book:
        book.new_page().insert_text((60, 90), "Some text.")
        book.set_toc([[1, "Fruit", 1, 72], [1, "Marine mammals", 1, 72]])
        book.save(tmp_path / "chapters.pdf")
    assert load_notes(tmp_path)[0].heading == ""


def test_merged_word_cell_is_read_once_and_separate_equal_cells_are_kept(tmp_path):
    book = Document()
    table = book.add_table(rows=2, cols=2)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Measurements"
    table.cell(1, 0).text = table.cell(1, 1).text = "metres"
    book.save(tmp_path / "table.docx")
    assert [p.text for p in load_notes(tmp_path)] == ["Measurements", "metres | metres"]


def test_docx_headings_tables_and_mixed_notes(tmp_path):
    book = Document()
    book.add_heading("Habitats", 1)
    book.add_paragraph("Lakes freeze.")
    table = book.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Trout"
    table.cell(0, 1).text = "Cold water"
    book.add_heading("Seasons", 2)
    book.add_paragraph("Spring thaw.")
    book.save(tmp_path / "notes.docx")
    (tmp_path / "plain.txt").write_text("Snow")
    (tmp_path / "~$notes.docx").write_text("temporary Word file")
    notes = load_notes(tmp_path)
    assert [p.heading for p in notes] == ["Habitats", "Habitats", "Seasons", ""]
    assert all(p.page is None for p in notes)
    assert Index(notes).search("trout water")[0].score == 2
    assert notes[-1].text == "Snow"


def test_skip_unreadable_documents_with_clear_warnings(tmp_path):
    make_pdf(tmp_path / "locked.pdf", locked=True)
    make_pdf(tmp_path / "scan.pdf", blank=True)
    (tmp_path / "bad.pdf").write_bytes(b"Not a book")
    (tmp_path / "bad.docx").write_bytes(b"Not a book")
    (tmp_path / "bad.txt").write_bytes(b"\xff")
    (tmp_path / "valid.md").write_text("Keep this note.")
    warnings = []
    notes = load_notes(tmp_path, warnings=warnings)
    assert [p.filename for p in notes] == ["valid.md"]
    assert len(warnings) == 5
    for reason in ("password", "OCR", "bad.pdf", "bad.docx", "UTF-8"):
        assert any(reason in warning for warning in warnings)
    assert all(str(tmp_path) not in warning for warning in warnings)


def test_locked_pdf_is_retryable_after_windows_writer_closes(tmp_path):
    winapi = pytest.importorskip("_winapi")
    path = tmp_path / "locked.pdf"
    make_pdf(path)
    handle = winapi.CreateFile(
        str(path), winapi.GENERIC_READ, 0, 0, winapi.OPEN_EXISTING, 0, 0
    )
    try:
        result = retrieval.read_for_search(path)
        assert result.retry and not result.passages
    finally:
        winapi.CloseHandle(handle)
    assert retrieval.read_for_search(path).passages


@pytest.mark.parametrize("method", ["Keywords", "BM25"])
def test_book_filter_page_citation_and_session_cache(tmp_path, monkeypatch, method):
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    make_pdf(tmp_path / "Trees.pdf")
    (tmp_path / "other.txt").write_text("maples\n\nmaples\n\nmaples")
    original = retrieval.read_note
    reads = []

    def observed(file):
        if file.parent == tmp_path:
            reads.append(file.name)
        return original(file)

    monkeypatch.setattr(retrieval, "read_note", observed)
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.selectbox[0].select("My notes").run()
    assert not app.exception
    app.selectbox[1].select("Trees.pdf").run()
    app.segmented_control[0].set_value(method).run()
    app.text_input[0].set_value("maples")
    app.button(key="submit_search").click().run()
    assert not app.exception
    html = " ".join(e.proto.body for e in app.get("html"))
    assert "Page 2" in html and "Silver" in html and "other.txt" not in html
    assert len(reads) == 2
    (tmp_path / "Trees.pdf").unlink()
    app.run()
    assert not app.exception
    assert "Silver" not in " ".join(e.proto.body for e in app.get("html"))
    assert len(reads) == 2  # Removing a book does not reread the remaining file.


def test_reject_renamed_non_pdf(tmp_path):
    (tmp_path / "pretend.pdf").write_text("untrusted data")
    with pytest.raises(ValueError):
        load_notes(tmp_path)


def test_empty_and_oversize_word_packages(tmp_path, monkeypatch):
    import document_readers

    Document().save(tmp_path / "empty.docx")
    with pytest.raises(ValueError, match="No readable paragraphs"):
        load_notes(tmp_path)
    monkeypatch.setattr(document_readers, "MAX_DOCX_EXPANDED", 10)
    with pytest.raises(ValueError, match="exceeds"):
        load_notes(tmp_path)


@pytest.mark.parametrize("mode", ["keyword", "phrase"])
def test_scope_before_top_three(tmp_path, mode):
    (tmp_path / "first.md").write_text("maples\n\nmaples\n\nmaples")
    make_pdf(tmp_path / "second.pdf")
    index = Index(load_notes(tmp_path))
    assert all(
        hit.paragraph.filename == "first.md" for hit in index.search("maples", mode)
    )
    hits = index.search("maples", mode, filename="second.pdf")
    assert len(hits) == 1 and hits[0].paragraph.page == 2


def test_private_cache_dropped_on_switch_to_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    make_pdf(tmp_path / "private.pdf")
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.selectbox[0].select("My notes").run()
    assert "private_index" in app.session_state
    app.selectbox[0].select("Harborlight Radio").run()
    assert "private_index" not in app.session_state
    assert not app.exception


def test_missing_private_folder_has_helpful_error(tmp_path, monkeypatch):
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path / "missing")
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.selectbox[0].select("My notes").run()
    assert not app.exception
    assert "Check folder access" in " ".join(e.proto.body for e in app.get("html"))


def test_same_book_in_both_folders_is_searchable_only_in_my_notes(
    tmp_path, monkeypatch
):
    demo = tmp_path / "notes"
    private = tmp_path / "private_notes"
    demo.mkdir()
    private.mkdir()
    monkeypatch.setattr(retrieval, "DEMO", demo)
    monkeypatch.setattr(retrieval, "PRIVATE", private)
    (demo / "schedule.md").write_text("Radio show")
    make_pdf(private / "Trees.pdf")
    (demo / "Trees.pdf").write_bytes((private / "Trees.pdf").read_bytes())

    app = AppTest.from_file("../app.py", default_timeout=15).run()
    for collection in ["Harborlight Radio", "My notes", "Harborlight Radio"]:
        app.selectbox[0].select(collection).run()
        app.text_input[0].set_value("maples")
        app.button(key="submit_search").click().run()
        assert not app.exception
        html = " ".join(e.proto.body for e in app.get("html"))
        if collection == "My notes":
            assert "Trees.pdf" in html and "Page 2" in html
        else:
            assert "No matches found" in html and "Trees.pdf" not in html


def test_whitespace_blocks_do_not_shift_pdf_citations(tmp_path):
    with pymupdf.open() as book:
        page = book.new_page()
        page.insert_text((60, 60), "    ")
        page.insert_text((60, 120), "Fox")
        book.save(tmp_path / "forest.pdf")

    assert load_notes(tmp_path) == [
        retrieval.Paragraph("forest.pdf", 1, "", "Fox", page=1)
    ]


def test_image_with_pdf_extension_is_skipped(tmp_path):
    image = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 2, 2), False)
    image.clear_with(255)
    (tmp_path / "image.pdf").write_bytes(image.tobytes("png"))
    warnings = []
    assert load_notes(tmp_path, warnings=warnings) == []
    assert warnings == ["Skipped image.pdf. Expected a PDF document."]


def test_unreadable_file_does_not_disclose_path_or_hide_valid_notes(
    tmp_path, monkeypatch
):
    (tmp_path / "locked.txt").write_text("Private")
    (tmp_path / "valid.txt").write_text("Readable")
    original = retrieval.read_note

    def simulate_access_error(path):
        if path.name == "locked.txt":
            raise PermissionError(str(path))
        return original(path)

    monkeypatch.setattr(retrieval, "read_note", simulate_access_error)
    warnings = []
    notes = load_notes(tmp_path, warnings=warnings)
    assert [p.text for p in notes] == ["Readable"]
    assert warnings == ["Skipped locked.txt. Check file access."]
