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


def test_total_includes_queue_when_profiling_is_off(monkeypatch):
    import api

    clock = [0.0]

    def wait_for_slot(timeout):
        clock[0] += 0.5
        return True

    monkeypatch.setenv("FOLIO_PROFILE", "0")
    monkeypatch.setattr(api, "perf_counter", lambda: clock[0])
    monkeypatch.setattr(api.inference, "acquire", wait_for_slot)
    monkeypatch.setattr(api.inference, "release", lambda: None)
    r = client.post(
        "/answer", json={"collection": "harborlight", "query": "nomatch9876"}
    )
    assert r.json()["timings_ms"]["total"] == 500


def test_load_server_uses_empty_collection_and_restores_settings(monkeypatch, tmp_path):
    import embeddings
    import retrieval

    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    (tmp_path / "fixture.txt").write_text("fictional fixture")
    previous = embeddings.CACHE_DIR
    with load_test.server():
        assert retrieval.PRIVATE != tmp_path
        assert not list(retrieval.note_files(retrieval.PRIVATE))
        assert embeddings.CACHE_DIR != previous
    assert retrieval.PRIVATE == tmp_path and embeddings.CACHE_DIR == previous


def test_small_bounded_load_report_has_no_persisted_queries(monkeypatch):
    monkeypatch.setattr(load_test, "available", lambda: 2048)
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


def test_optional_demo_bm25_reuses_only_identical_content(monkeypatch, tmp_path):
    import retrieval
    import service

    monkeypatch.setenv("FOLIO_REUSE_DEMO", "1")
    monkeypatch.setattr(retrieval, "DEMO", tmp_path)
    f = tmp_path / "a.md"
    f.write_text("apple")
    builds = []
    init = service.BM25Index.__init__

    def count(self, docs):
        builds.append(1)
        init(self, docs)

    monkeypatch.setattr(service.BM25Index, "__init__", count)
    data = {"collection": "harborlight", "retrieval": "bm25", "query": "apple"}
    assert client.post("/search", json=data).json()["results"]
    assert (
        client.post("/search", json={**data, "query": "other"}).json()["results"] == []
    )
    assert len(builds) == 1
    f.write_text("other")
    assert client.post("/search", json=data).json()["results"] == []
    assert len(builds) == 2
    monkeypatch.setattr(retrieval, "PRIVATE", tmp_path)
    for _ in range(2):
        client.post("/search", json={**data, "collection": "private"})
    assert len(builds) == 4
    monkeypatch.delenv("FOLIO_REUSE_DEMO")
    client.post("/search", json=data)
    assert len(builds) == 5


def test_load_runner_stops_before_first_request_on_low_memory(monkeypatch):
    monkeypatch.setattr(load_test, "available", lambda: 512)
    monkeypatch.setattr(load_test, "send", lambda *args: pytest.fail("Must not send"))
    result = load_test.run([1], 1, ["keyword"])
    assert not result["completed"] and not result["workloads"]


def test_parity_locates_draft_changes(monkeypatch):
    import answer_parity

    replies = iter([[], [{"source": 1, "answer": "Monday"}], [], []] * 14)
    monkeypatch.setattr(answers, "chat", lambda p: next(replies))
    report = answer_parity.compare()
    assert all(
        "prompt" not in r["varied"] and "results" not in r["varied"]
        for r in report["rows"]
    )
    assert "draft" in report["rows"][0]["within_setting"]
