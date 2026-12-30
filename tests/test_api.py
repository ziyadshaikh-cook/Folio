import pymupdf
import pytest
from fastapi.testclient import TestClient

import retrieval
from api import app

client = TestClient(app, base_url="http://localhost")


def test_microphone_search():
    response = client.post(
        "/search",
        json={
            "collection": "harborlight",
            "query": "When should I return borrowed microphones?",
        },
    )
    assert response.status_code == 200
    first = response.json()["results"][0]
    assert (first["id"], first["score"], first["page"]) == ("field.md:007", 3, None)
    assert "noon on Monday" in first["text"]


def test_private_pdf_scope_and_collection_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    with pymupdf.open() as book:
        book.new_page().insert_text((60, 70), "Searchable telescope.")
        book.save(tmp_path / "book.pdf")
    (tmp_path / "bad.txt").write_bytes(b"\xff")
    payload = {"collection": "private", "query": "telescope", "filename": "book.pdf"}
    result = client.post("/search", json=payload).json()
    assert result["warnings"] == []
    assert [(r["id"], r["page"]) for r in result["results"]] == [("book.pdf:001", 1)]
    assert (
        client.post("/search", json={**payload, "query": "kiwi"}).json()["results"]
        == []
    )
    assert client.post("/search", json={**payload, "filename": None}).json()["warnings"]
    assert (
        client.post("/search", json={**payload, "filename": "../book.pdf"}).status_code
        == 404
    )
    assert (
        client.post(
            "/search", json={**payload, "collection": "harborlight"}
        ).status_code
        == 404
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"query": "  "},
        {"query": "x" * 501},
        {"collection": "elsewhere"},
        {"method": "bm25"},
    ],
)
def test_invalid_request(changes):
    payload = {"query": "demo", "collection": "harborlight", **changes}
    assert client.post("/search", json=payload).status_code == 422
