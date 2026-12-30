import json

import pytest

import answers
import rag_eval as ev
from compare import load_split
from retrieval import Paragraph


def test_paired_full_split_keeps_key_out_and_separates_failures(monkeypatch):
    seen = []

    def model(payload):
        msg = json.loads(payload["messages"][1]["content"])
        assert set(msg) == {"notes", "question"}
        assert all(set(r) == {"heading", "source", "text"} for r in msg["notes"])
        seen.append(msg)
        return [{"source": 1, "answer": "invented"}]

    monkeypatch.setattr(answers, "chat", model)
    result = ev.evaluate("practice")
    rows = {r["id"]: r for r in result["rows"]}
    assert len(rows) == 14 and seen
    assert rows["P01"]["retrieved"]["first_failure"] == "citation_verification"
    assert rows["P05"]["retrieved"]["first_failure"] == "retrieval"
    assert rows["P05"]["oracle"]["first_failure"] == "citation_verification"
    assert rows["P12"]["oracle"]["outcome"] == "correct_refusal"
    assert rows["P01"]["retrieved"]["draft"][0]["exact_quote"] is False
    assert result["summary"]["retrieved"]["semantic_correct"] is None
    assert result["summary"]["retrieval"]["complete_at_3"]["numerator"] == 7
    assert result["summary"]["oracle"]["latency_ms"].get("retrieval") is None
    assert ev.review_rows(result)[0]["decision"] is None


def test_ranking_context_and_generation_are_distinct(monkeypatch):
    monkeypatch.setattr(answers, "chat", lambda p: [])
    p = Paragraph("a", 1, "", "Cats eat fish.")
    other = Paragraph("b", 1, "", "Birds fly.")

    def arm(ps, candidates):
        return ev.arm(
            "What do cats eat?",
            ps,
            {p.id: "fish"},
            {p.id: p, other.id: other},
            candidates=candidates,
        )

    assert arm([other], [other.id, p.id])["first_failure"] == "ranking"
    assert arm([other, p], [other.id, p.id])["first_failure"] == "context_selection"
    assert arm([p], [p.id])["first_failure"] == "generation"
    assert arm([p], [p.id])["outcome"] == "false_refusal"
    monkeypatch.setattr(answers, "chat", lambda p: [{"source": 1, "answer": "fish"}])
    assert arm([p], [p.id])["outcome"] == "reference_match"
    assert arm([p], [p.id])["first_failure"] == "unknown"


def test_service_errors_stay_in_denominator(monkeypatch):
    def offline(payload):
        raise answers.AnswerError("offline") from TimeoutError()

    monkeypatch.setattr(answers, "chat", offline)
    r = ev.evaluate("validation")
    assert r["rows"][0]["oracle"]["first_failure"] == "infrastructure"
    s = r["summary"]["oracle"]
    assert s["timeouts"]["numerator"] == 30
    assert s["false_refusals"]["denominator"] == 30
    assert s["false_refusals"]["numerator"] == 0
    assert s["correct_refusals"]["numerator"] == 12


def test_scoring_rejects_missing_labels_or_unknown_split():
    with pytest.raises(KeyError):
        ev.evaluate("unknown")
    ps, cases = load_split("practice")
    with pytest.raises(ValueError):
        ev.labels(cases, {p.id: p for p in ps}, {})


def test_review_is_blind_to_automatic_verdict_and_rescores_only_decisions(monkeypatch):
    monkeypatch.setattr(answers, "chat", lambda p: [])
    report = ev.evaluate("practice")
    rows = ev.review_rows(report)
    assert "first_failure" not in rows[0]
    rows[0].update(decision="false_refusal", failure="generation", notes="No response")
    result = ev.grade(report, rows)
    assert result["retrieved"]["reviewed"] == 1
    assert result["retrieved"]["pending"] == 13
    assert result["oracle"]["correct"] is None
    rows[0]["id"] = "bad"
    with pytest.raises(ValueError):
        ev.grade(report, rows)
