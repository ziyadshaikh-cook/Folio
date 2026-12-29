import os

from streamlit.testing.v1 import AppTest


def page(app):
    assert not app.exception
    return " ".join(element.proto.body for element in app.get("html"))


def test_replaced_file_and_explicit_reload_refresh_same_metadata(tmp_path, monkeypatch):
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    note = tmp_path / "room.txt"
    note.write_text("Room 41.")
    stamp = note.stat()
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    app.selectbox[0].select("My notes").run()
    app.text_input[0].set_value("Room")
    app.button(key="submit_search").click().run()
    assert "41." in page(app)
    replacement = tmp_path / "replacement"
    replacement.write_text("Room 72.")
    os.utime(replacement, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    replacement.replace(note)
    app.run()
    assert "72." in page(app) and "41." not in page(app)
    note.write_text("Room 83.")
    os.utime(note, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    app.button(key="reload_notes").click().run()
    assert "83." in page(app) and "72." not in page(app)


def test_temporary_read_failure_recovers_on_next_run(tmp_path, monkeypatch):
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    (tmp_path / "loan.txt").write_text("Books are due Friday.")
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    with monkeypatch.context() as locked:

        def denied(path):
            raise PermissionError()

        locked.setattr(retrieval, "read_note", denied)
        app.selectbox[0].select("My notes").run()
    assert "Check file access" in page(app)
    app.run()
    assert "Check file access" not in page(app)
    app.text_input[0].set_value("Books")
    app.button(key="submit_search").click().run()
    assert "Friday." in page(app)


def test_embedding_scope_and_session(tmp_path, monkeypatch, tied_embeddings):
    import embeddings
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    (tmp_path / "a.md").write_text("first\n\nsecond\n\nthird", encoding="utf8")
    selected = tmp_path / "b.md"
    selected.write_text("private example", encoding="utf8")
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    assert "Embeddings" in app.segmented_control[0].options
    app.selectbox[0].select("My notes").run()
    app.selectbox[1].select("b.md").run()
    app.segmented_control[0].set_value("Embeddings").run()
    app.text_input[0].set_value("example")
    app.button(key="submit_search").click().run()
    assert "Cosine" in page(app) and "private example" in page(app)
    assert "first</p>" not in page(app)
    cached = app.session_state["private_embeddings"]
    cached.truncated = 1
    app.run()
    assert app.session_state["private_embeddings"] is cached
    assert "256 tokens" in app.caption[0].value
    selected.write_text("updated contents", encoding="utf8")
    app.run()
    assert "updated contents" in page(app)
    assert app.session_state["private_embeddings"].reused_files == 1
    app.selectbox[0].select("Harborlight Radio").run()
    assert "private_embeddings" not in app.session_state
    assert "updated contents" not in page(app)
    assert "Cosine" in page(app)

    app.selectbox[0].select("My notes").run()
    app.selectbox[1].select("b.md").run()
    app.text_input[0].set_value("example")
    app.button(key="submit_search").click().run()
    assert "updated contents" in page(app)
    assert app.session_state["private_embeddings"].reused_files == 2

    monkeypatch.setattr(embeddings, "model_key", lambda: b"replacement")
    app.run()
    refreshed = app.session_state["private_embeddings"]
    assert refreshed.model_key == b"replacement" and refreshed.reused_files == 0


def test_combined_shares_indexes_and_explains_ranks(
    tmp_path, monkeypatch, tied_embeddings
):
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    (tmp_path / "notes.txt").write_text("first\n\nsecond", encoding="utf8")
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    app.selectbox[0].select("My notes").run()
    app.segmented_control[0].set_value("Combined")
    app.text_input[0].set_value("second")
    app.button(key="submit_search").click().run()
    html = page(app)
    assert "RRF 0.03252" in html
    assert "BM25 #1" in html and "Embeddings #2" in html
    assert "BM25 outside top 20" in html
    dense = app.session_state["private_embeddings"]
    sparse = app.session_state["private_bm25"]
    app.segmented_control[0].set_value("Embeddings").run()
    app.segmented_control[0].set_value("BM25").run()
    assert app.session_state["private_embeddings"] is dense
    assert app.session_state["private_bm25"] is sparse


def test_embeddings_failure_keeps_original_methods(monkeypatch):
    import embeddings

    def unavailable():
        raise embeddings.EmbeddingError("private error detail")

    monkeypatch.setattr(embeddings, "load_encoder", unavailable)
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    assert "Embeddings" in app.segmented_control[0].options
    app.segmented_control[0].set_value("Embeddings").run()
    assert "MiniLM" in page(app) and "private error" not in page(app)
    app.segmented_control[0].set_value("Combined").run()
    assert "MiniLM" in page(app) and "private error" not in page(app)
    app.segmented_control[0].set_value("Keywords").run()
    assert "Top passages" in page(app)


def test_bm25_private_session_and_refresh(tmp_path, monkeypatch):
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    note = tmp_path / "loan.md"
    note.write_text("## OR-17\n\nReturn the scope.", encoding="utf-8")
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    app.selectbox[0].select("My notes").run()
    assert app.segmented_control[0].value == "Keywords"
    assert "BM25" in app.segmented_control[0].options
    app.segmented_control[0].set_value("BM25").run()
    app.text_input[0].set_value("OR-17")
    app.button(key="submit_search").click().run()
    assert "BM25 score" in page(app) and "<mark>17</mark>" in page(app)
    cache = app.session_state["private_bm25"]
    app.run()
    assert app.session_state["private_bm25"] is cache
    note.write_text("## Camera\n\nNew instructions.", encoding="utf-8")
    app.run()
    assert "No matches" in page(app)
    app.selectbox[0].select("Harborlight Radio").run()
    assert "private_bm25" not in app.session_state
    assert "BM25 score" in page(app)
    app.segmented_control[0].set_value("Keywords").run()
    assert "One point per distinct" in page(app)


def test_missing_fts5_keeps_keywords_available(monkeypatch):
    import sqlite3

    import bm25

    def unavailable(*args, **kwargs):
        raise sqlite3.OperationalError("private error detail")

    monkeypatch.setattr(bm25.BM25Index, "__init__", unavailable)
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    assert "BM25" in app.segmented_control[0].options
    app.segmented_control[0].set_value("BM25").run()
    assert "FTS5" in page(app) and "private error" not in page(app)
    app.segmented_control[0].set_value("Combined").run()
    assert "FTS5" in page(app) and "private error" not in page(app)
    app.segmented_control[0].set_value("Keywords").run()
    assert "Top passages" in page(app)


def test_search_flow():
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    assert 'src="data:image/svg+xml;base64,' in page(app)
    assert "<svg" not in page(app)
    assert "When does the archive backup run" in app.text_input[0].value
    app.text_input[0].set_value("When should I return borrowed microphones?")
    app.button(key="submit_search").click().run()
    view = page(app)
    assert "field.md" in view and "Microphone" in view
    assert "blue locker" in view and "Score 3" in view
    app.segmented_control[0].set_value("Literal phrase").run()
    assert "No matches" in page(app)
    app.text_input[0].set_value("borrowed microphones")
    app.button(key="submit_search").click().run()
    assert "Score 1" in page(app)
    app.text_input[0].set_value("   ")
    app.button(key="submit_search").click().run()
    assert "Enter a word" in page(app)


def test_private_collection_is_separate(tmp_path, monkeypatch):
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    app.selectbox[0].select("My notes").run()
    assert "private_notes" in page(app)
    (tmp_path / "one.md").write_text(
        "# Example\n![x](https://invalid) <img src=x> apple"
    )
    app.run()
    assert app.text_input[0].value == ""
    app.text_input[0].set_value("apple")
    app.button(key="submit_search").click().run()
    view = page(app)
    assert "&lt;img src=x&gt;" in view and "one.md" in view
    assert "archive.md" not in view
    (tmp_path / "bad.txt").write_bytes(b"\xff")
    app.run()
    assert "UTF-8" in page(app)


def test_unpaged_context_is_plain_text_without_extra_results(tmp_path, monkeypatch):
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    before = "<img src=x> ![image](https://invalid)"
    (tmp_path / "doc.md").write_text(f"{before}\n\nneedle\n\nfinish", encoding="utf8")
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    app.selectbox[0].select("My notes").run()
    app.text_input[0].set_value("needle")
    app.button(key="submit_search").click().run()
    html = page(app)
    assert html.count('<article class="passage">') == 1 and "Score 1" in html
    assert before not in html
    assert [item.value for item in app.expander[0].text] == [before, "finish"]
