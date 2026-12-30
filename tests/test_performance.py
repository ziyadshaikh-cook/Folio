import json

import pytest
from fastapi.testclient import TestClient

import answers
import experiments
import load_test
from api import app

client = TestClient(app, base_url="http://localhost")


def test_stage_metrics_no_sensitive_labels(monkeypatch, tied_embeddings):
    question = "Should secret123 be returned?"
    monkeypatch.setattr(answers, "chat", lambda p: [])
    payload = {"query": question, "retrieval": "combined", "collection": "harborlight"}
    res = client.post("/answer", json=payload)
    times = res.json()["timings_ms"]
    assert {
        "file_read",
        "parsing",
        "discovery",
        "index_build",
        "bm25",
        "query_embedding",
        "vector",
        "fusion",
        "instruction_filter",
        "context",
        "generation",
        "verification",
    } <= set(times)
    assert times["total"] >= times["retrieval"] and min(times.values()) >= 0
    payload["retrieval"] = "secret-method"
    assert client.post("/search", json=payload).status_code == 422
    response = client.get("/metrics")
    text = response.text
    assert response.status_code == 200
    assert "folio_requests_total" in text and "folio_stage_seconds_bucket" in text
    assert "folio_refusals_total" in text and "folio_cache_total" in text
    for token in ("secret", "field.md", "harborlight", "microphones", "private_notes"):
        assert token not in text


def test_profiling_switch_and_timeout(monkeypatch):
    monkeypatch.setenv("FOLIO_PROFILE", "0")
    payload = {"query": "microphones", "collection": "harborlight"}
    assert "file_read" not in client.post("/search", json=payload).json()["timings_ms"]
    monkeypatch.delenv("FOLIO_PROFILE")

    def timeout(*a, **k):
        raise answers.AnswerError() from TimeoutError()

    monkeypatch.setattr(answers, "local_json", timeout)
    r = client.post("/search", json={**payload, "rewrite": "rewrite"})
    assert r.json()["rewrite_status"] == "timeout"
    assert "folio_timeouts_total" in client.get("/metrics").text


def test_small_bounded_load_report_has_no_persisted_queries(monkeypatch):
    with pytest.raises(ValueError):
        load_test.run([11], 2, ["keyword"])
    with pytest.raises(ValueError):
        load_test.run([1], 2, ["https://example.org"])
    report = load_test.run([1], 3, ["keyword", "invalid"])
    assert report["workloads"][0]["latency_ms"]["samples"] == 3
    assert report["workloads"][0]["latency_ms"]["p99"] is None
    assert report["workloads"][1]["status"] == {"422": 3}
    assert "microphones" not in json.dumps(report)
    assert experiments.distribution(range(100))["p99"] == 98


def test_timeout_counted_without_removing_slow_requests():
    r = load_test.summarize(
        [
            {"status": "timeout", "ms": 15.0, "stages": {}},
            {"status": "200", "ms": 2.0, "stages": {}},
        ],
        0.1,
    )
    assert r["timeouts"]["numerator"] == 1 and r["failures"]["numerator"] == 1
    assert r["latency_ms"]["samples"] == 2 and r["requests_per_second"] == 20
