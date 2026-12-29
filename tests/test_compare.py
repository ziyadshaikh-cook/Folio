import json
import runpy
import sys

import pytest

from compare import SPLITS, benchmark, latency, load_split, summarize
from retrieval import ROOT


def test_combined_comparison_records_the_rule_and_both_source_ranks(tied_embeddings):
    report = benchmark("practice", "combined")
    assert report["fusion"] == {"k": 60, "depth": 20}
    assert report["identical"] == 14
    assert report["timing_ms"]["samples"] == 70
    for row in report["rows"]:
        assert len(row["ranked"]) == len(row["source_ranks"]) == 3
        for score, ranks in zip(row["scores"], row["source_ranks"], strict=True):
            assert score == pytest.approx(sum(1 / (60 + x) for x in ranks if x))


def test_embeddings_comparison_uses_all_approved_cases(tied_embeddings):
    report = benchmark("validation", "embeddings")
    assert report["identical"] == 42
    assert report["vector_bytes"] == 72 * 4
    assert report["truncated_passages"] == 0
    assert report["timing_ms"]["samples"] == 210


def test_cli_explains_missing_embeddings(monkeypatch, capsys):
    import embeddings

    def unavailable():
        raise embeddings.EmbeddingError("Missing local model")

    monkeypatch.setattr(embeddings, "load_encoder", unavailable)
    monkeypatch.setattr(sys, "argv", ["compare.py", "--method", "embeddings"])
    with pytest.raises(SystemExit) as error:
        runpy.run_module("compare", run_name="__main__")
    assert error.value.code == 2
    assert "Missing local model" in capsys.readouterr().err


def test_complete_evidence_and_reciprocal_rank_are_different():
    rows = [
        {"required": ["a", "b"], "ranked": ["other", "b"]},
        {"required": ["a"], "ranked": ["a"]},
        {"required": ["b"], "ranked": []},
        {"required": [], "ranked": ["other"]},
    ]
    result = summarize(rows)
    assert result["complete_at_3"] == 1
    assert result["mrr_at_3"] == 0.5
    assert result["false_positives"] == 1
    assert summarize(rows[-1:])["mrr_at_3"] is None


def test_keyword_comparison_matches_saved_practice_ranks():
    frozen = json.loads((ROOT / "baseline/practice-results.json").read_text("utf-8"))
    result = benchmark("practice", "keyword")
    for row, case in zip(result["rows"], frozen["cases"], strict=True):
        assert row["id"] == case["id"]
        assert row["ranked"] == [hit["id"] for hit in case["keyword"]]
        assert row["scores"] == [hit["score"] for hit in case["keyword"]]


def test_validation_isolated_and_repeatable():
    with pytest.raises(KeyError):
        load_split("unknown")
    result = benchmark("validation", "bm25")
    assert result["paragraphs"] == 72
    assert result["overall"]["answerable"] == 30
    assert result["overall"]["unanswerable"] == 12
    assert result["identical"] == 42
    assert result["timing_ms"]["samples"] == 210
    assert len(result["by_kind"]) == 4
    assert all(len(row["ranked"]) <= 3 for row in result["rows"])


def test_stale_quotes_are_rejected(monkeypatch):
    original = json.loads

    def stale(data):
        cases = original(data)
        cases[0]["evidence"][0]["quote"] = "Changed"
        return cases

    monkeypatch.setattr(json, "loads", stale)
    with pytest.raises(ValueError, match="V01"):
        load_split("validation")


def test_validation_rejects_unapproved_files_before_reading(tmp_path, monkeypatch):
    (tmp_path / "unexpected.md").touch()
    monkeypatch.setitem(SPLITS, "validation", (tmp_path, tmp_path / "unused.json"))
    with pytest.raises(ValueError, match="six approved"):
        load_split("validation")


def test_nearest_rank_p95_in_milliseconds():
    result = latency([n * 1_000_000 for n in range(20, 0, -1)])
    assert result == {"samples": 20, "median": 10.5, "p95": 19}


def test_timed_repetitions_checked_separately_from_rebuild(monkeypatch):
    from retrieval import Index

    original = Index.search

    def intermittent(index, query):
        index.calls = getattr(index, "calls", 0) + 1
        hits = original(index, query)
        return [] if index.calls == 15 else hits

    monkeypatch.setattr(Index, "search", intermittent)
    result = benchmark("practice", "keyword")
    assert result["identical"] == 14
    assert result["timed_identical"] == 69
    assert result["timing_ms"]["samples"] == 70


def test_cli_selects_only_requested_split_and_method(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["compare.py", "--split", "validation", "--method", "keyword"]
    )
    runpy.run_module("compare", run_name="__main__")
    report = json.loads(capsys.readouterr().out)
    assert list(report) == ["validation"]
    assert list(report["validation"]) == ["keyword"]
    assert report["validation"]["keyword"]["identical"] == 42
