from streamlit.testing.v1 import AppTest


def page(app):
    assert not app.exception
    return " ".join(element.proto.body for element in app.get("html"))


def test_search_flow():
    app = AppTest.from_file("../app.py", default_timeout=12).run()
    assert 'src="data:image/svg+xml;base64,' in page(app)
    assert "<svg" not in page(app)
    assert "When does the archive backup run" in app.text_input[0].value
    app.text_input[0].set_value("When should I return borrowed microphones?")
    app.button[0].click().run()
    view = page(app)
    assert "field.md" in view and "Microphone" in view
    assert "blue locker" in view and "Score 3" in view
    app.segmented_control[0].set_value("Literal phrase").run()
    assert "No matches" in page(app)
    app.text_input[0].set_value("borrowed microphones")
    app.button[0].click().run()
    assert "Score 1" in page(app)
    app.text_input[0].set_value("   ")
    app.button[0].click().run()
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
    app.button[0].click().run()
    view = page(app)
    assert "&lt;img src=x&gt;" in view and "one.md" in view
    assert "archive.md" not in view
    (tmp_path / "bad.txt").write_bytes(b"\xff")
    app.run()
    assert "UTF-8" in page(app)
