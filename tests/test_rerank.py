"""Ranking contracts using synthetic passages, plus optional real CPU inference."""

import socket
from contextlib import closing

import pytest
from streamlit.testing.v1 import AppTest

from bm25 import BM25Index
from combined import CombinedIndex
from embeddings import EmbeddingIndex
from retrieval import Paragraph


@pytest.fixture
def scorer(monkeypatch):
    import rerank

    class Scorer:
        def __init__(self):
            self.calls = []

        def score(self, query, texts):
            self.calls.append((query, texts))
            return [i - 30.0 for i in range(len(texts))]

    fake = Scorer()
    monkeypatch.setattr(rerank, "load_reranker", lambda: fake)
    return fake


def test_only_top_twenty_are_scored_and_negative_logits_are_valid(
    tied_embeddings, scorer
):
    from rerank import RerankedIndex

    docs = [Paragraph("a.pdf", n, "", f"line {n}", n) for n in range(1, 26)]
    docs.append(Paragraph("b.pdf", 1, "Title", "other", 8))
    with closing(BM25Index(docs)) as bm:
        combined = CombinedIndex(bm, EmbeddingIndex(docs))
        original = combined.search("line")
        index = RerankedIndex(combined)
        assert not index.search("?!") and not scorer.calls
        hits = index.search("line")
        assert [h.combined_rank for h in hits] == [20, 19, 18]
        assert [h.score for h in hits] == [-11, -12, -13]
        assert scorer.calls == [("line", [f"line {i}" for i in range(1, 21)])]
        assert original == combined.search("line") and len(original) == 3
        assert index.search("line", filename="b.pdf")[0].paragraph == docs[-1]
        assert scorer.calls[-1] == ("line", ["Title\nother"])
        assert not index.search("line", filename="absent")


def test_equal_scores_keep_combined_order_and_bad_scores_fail(tied_embeddings, scorer):
    from rerank import RerankedIndex, RerankError

    docs = [
        Paragraph("a.md", n, "", t) for n, t in enumerate(["one", "two", "three"], 1)
    ]
    with closing(BM25Index(docs)) as bm:
        combined = CombinedIndex(bm, EmbeddingIndex(docs))
        index = RerankedIndex(combined)
        scorer.score = lambda q, texts: [0.0] * len(texts)
        assert [h.paragraph for h in index.search("three")] == [
            h.paragraph for h in combined.search("three")
        ]
        scorer.score = lambda q, texts: [float("nan")] * len(texts)
        with pytest.raises(RerankError):
            index.search("three")


def test_ui_opt_in_and_missing_model(monkeypatch, tied_embeddings, scorer):
    import rerank

    app = AppTest.from_file("../app.py", default_timeout=15).run()
    assert app.segmented_control[0].value == "Keywords"
    app.segmented_control[0].set_value("Reranked").run()
    assert not app.exception
    html = " ".join(x.proto.body for x in app.get("html"))
    assert "Rerank -11" in html and "Combined #20" in html
    assert html.count('<article class="passage">') == 3

    def missing():
        raise rerank.RerankError("private detail")

    monkeypatch.setattr(rerank, "load_reranker", missing)
    app.run()
    html = " ".join(x.proto.body for x in app.get("html"))
    assert "Reranking is unavailable" in html and "private detail" not in html
    app.segmented_control[0].set_value("Combined").run()
    assert not app.exception and any("RRF" in x.proto.body for x in app.get("html"))


def test_validation_comparison_tracks_original_rank(tied_embeddings, scorer):
    from compare import benchmark

    report = benchmark("validation", "reranked")
    assert report["identical"] == 42
    assert report["rows"][0]["combined_ranks"] == [20, 19, 18]
    assert report["timing_ms"]["samples"] == 210


def test_missing_files_are_local_errors(tmp_path, monkeypatch):
    import rerank

    monkeypatch.setattr(rerank, "MODEL_DIR", tmp_path)
    with pytest.raises(rerank.RerankError):
        rerank.CrossEncoder()


def test_real_model_pairs_on_cpu_without_network(monkeypatch):
    import rerank

    if not (rerank.MODEL_DIR / "model.safetensors").exists():
        pytest.skip("Optional reranking model is not installed")

    def offline(*args, **kwargs):
        pytest.fail("Unexpected network connection")

    monkeypatch.setattr(socket.socket, "connect", offline)
    model = rerank.load_reranker()
    assert next(model.model.parameters()).device.type == "cpu"
    scores = model.score(
        "What do bees make?",
        ["Bees make honey.", "A telescope observes stars.", "word " * 700],
    )
    assert len(scores) == 3 and scores[0] > scores[1]
