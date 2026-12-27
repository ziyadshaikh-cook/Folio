"""Small synthetic vectors exercise ranking even without a model installation."""

import numpy as np
import pytest

import embeddings
from retrieval import Paragraph


class Encoder:
    def encode(self, texts):
        vectors = {
            "alpha": [1, 0],
            "beta": [0, 1],
            "opposite": [-1, 0],
            "x": [1, 0],
            "y": [0, 1],
            "Astronomy\nscope": [0.8, 0.6],
        }
        return np.array([vectors[t] for t in texts], dtype=np.float32), 0


def test_ranking_uses_heading_and_body_and_filters_before_cutoff(monkeypatch):
    monkeypatch.setattr(embeddings, "load_encoder", Encoder)
    page = Paragraph("manual.pdf", 7, "Astronomy", "scope", 15)
    docs = [Paragraph(f"{f}.md", 1, "", "alpha") for f in "dcba"]
    docs += [page, Paragraph("other", 1, "", "opposite")]
    index = embeddings.EmbeddingIndex(docs)
    assert [h.paragraph.filename for h in index.search("x")] == ["a.md", "b.md", "c.md"]
    assert index.search("y")[0].paragraph is page
    assert index.search("x", filename="manual.pdf")[0].score == pytest.approx(0.8)
    assert not index.search("x", filename="other")
    assert not index.search("x", filename="missing")
    assert not index.search("?!")
    assert index.vector_bytes == len(docs) * 2 * 4


def test_empty_collection_needs_no_model(monkeypatch):
    monkeypatch.setattr(embeddings, "load_encoder", lambda: pytest.fail("model loaded"))
    assert not embeddings.EmbeddingIndex([]).search("x")


def test_missing_model_stays_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(embeddings, "MODEL_DIR", tmp_path)
    with pytest.raises(embeddings.EmbeddingError):
        embeddings.MiniLM()


def test_incomplete_installation_reports_setup_problem(tmp_path, monkeypatch):
    (tmp_path / "model.safetensors").touch()
    monkeypatch.setattr(embeddings, "MODEL_DIR", tmp_path)
    with pytest.raises(embeddings.EmbeddingError, match="local CPU encoder"):
        embeddings.MiniLM()


def test_real_cpu_model_offline(monkeypatch):
    """Exercise actual weights when the optional local setup is installed."""
    import socket

    if not (embeddings.MODEL_DIR / "model.safetensors").is_file():
        pytest.skip("Optional MiniLM files are not installed")

    def block_connection(*args, **kwargs):
        pytest.fail("Offline inference attempted a network connection")

    monkeypatch.setattr(socket.socket, "connect", block_connection)
    encoder = embeddings.load_encoder()
    assert next(encoder.model.parameters()).device.type == "cpu"
    texts = ["Return the borrowed microphone.", "sky " * 300]
    vectors, truncated = encoder.encode(texts)
    assert truncated == 1
    assert vectors.shape == (2, 384)
    assert vectors.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    single, _ = encoder.encode(texts[:1])
    np.testing.assert_allclose(vectors[0], single[0], atol=1e-5)
    docs = [
        Paragraph("book.pdf", 1, "", texts[0], 22),
        Paragraph("book.pdf", 2, "", "The mountain is covered in snow.", 23),
    ]
    index = embeddings.EmbeddingIndex(docs)
    assert index.search("When do I bring back the mic?")[0].paragraph == docs[0]
