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


@pytest.fixture
def local_encoder(tmp_path, monkeypatch):
    model = tmp_path / "model"
    model.mkdir()
    for name in ("model.safetensors", "tokenizer.json", "config.json"):
        (model / name).write_bytes(b"fixture")
    calls = []

    class TrackingEncoder(Encoder):
        def encode(self, texts):
            calls.append(texts)
            vectors, _ = super().encode(texts)
            return vectors, texts.count("beta")

    monkeypatch.setattr(embeddings, "MODEL_DIR", model)
    monkeypatch.setattr(embeddings, "DIMENSIONS", 2)
    monkeypatch.setattr(embeddings, "MiniLM", TrackingEncoder)
    monkeypatch.setattr(embeddings, "CACHE_DIR", tmp_path / "cache")
    yield calls
    embeddings._encoder_for.cache_clear()


def test_reuse_by_file_keeps_order_scores_and_truncation(local_encoder):
    a = Paragraph("private.pdf", 1, "", "alpha", 2)
    b = Paragraph("other.txt", 1, "", "beta")
    first = embeddings.EmbeddingIndex([a, b], cache_scope="private")
    expected = first.search("x")
    local_encoder.clear()
    again = embeddings.EmbeddingIndex([b, a], cache_scope="private")
    assert again.reused_files == 2 and again.truncated == 1
    assert again.search("x") == expected
    assert local_encoder == [["x"]]
    changed = Paragraph("private.pdf", 1, "Astronomy", "scope", 2)
    updated = embeddings.EmbeddingIndex([changed, b], cache_scope="private")
    assert updated.reused_files == 1
    assert local_encoder[-1] == ["Astronomy\nscope"]
    assert updated.search("x")[0].paragraph == changed
    assert not embeddings.EmbeddingIndex([b], cache_scope="private").search("x")
    assert embeddings.EmbeddingIndex([b], cache_scope="demo").reused_files == 0
    assert len(list(embeddings.CACHE_DIR.iterdir())) == 3
    for file in embeddings.CACHE_DIR.iterdir():
        assert "private.pdf" not in file.name and b"scope" not in file.read_bytes()


@pytest.mark.parametrize(
    "asset", ["model.safetensors", "tokenizer.json", "config.json"]
)
def test_model_change_refreshes_weights_and_vectors(local_encoder, asset):
    docs = [Paragraph("a.md", 1, "", "alpha")]
    before = embeddings.EmbeddingIndex(docs, cache_scope="private")
    (embeddings.MODEL_DIR / asset).write_bytes(b"updated model")
    after = embeddings.EmbeddingIndex(docs, cache_scope="private")
    assert after.encoder is not before.encoder
    assert local_encoder == [["alpha"], ["alpha"]]


def test_damaged_cache_is_rebuilt(local_encoder):
    docs = [Paragraph("a.md", 1, "", "alpha")]
    embeddings.EmbeddingIndex(docs, cache_scope="private")
    (file,) = embeddings.CACHE_DIR.iterdir()
    original = file.read_bytes()
    for damaged in (b"partial write", original[:-1] + b"!"):
        file.write_bytes(damaged)
        index = embeddings.EmbeddingIndex(docs, cache_scope="private")
        assert index.reused_files == 0
        assert file.read_bytes() == original


def test_unwritable_cache_keeps_search_available(local_encoder):
    embeddings.CACHE_DIR.write_bytes(b"unrelated")
    docs = [Paragraph("a.md", 1, "", "alpha")]
    index = embeddings.EmbeddingIndex(docs, cache_scope="private")
    assert index.cache_error and index.search("x")[0].paragraph == docs[0]
    assert embeddings.CACHE_DIR.read_bytes() == b"unrelated"
