"""Synthetic vectors for UI and benchmark tests without a model download."""

import pytest


@pytest.fixture
def tied_embeddings(monkeypatch):
    import numpy as np

    import embeddings

    class Encoder:
        def encode(self, texts):
            return np.ones((len(texts), 1), dtype=np.float32), 0

    monkeypatch.setattr(embeddings, "load_encoder", Encoder)
