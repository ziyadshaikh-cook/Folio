"""Synthetic vectors for UI and benchmark tests without a model download."""

import pytest


@pytest.fixture
def tied_embeddings(monkeypatch, tmp_path):
    import numpy as np

    import embeddings

    class Encoder:
        def encode(self, texts):
            return np.ones((len(texts), 1), dtype=np.float32), 0

    monkeypatch.setattr(embeddings, "load_encoder", Encoder)
    monkeypatch.setattr(embeddings, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(embeddings, "model_key", lambda: b"test")
    monkeypatch.setattr(embeddings, "DIMENSIONS", 1)
