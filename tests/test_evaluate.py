import json
import runpy
from pathlib import Path

import pytest

import evaluate
from evaluate import measure, practice_report


def test_strict_evidence_and_false_positives():
    rows = [
        ({"a", "b"}, ["b", "c", "a"]),
        ({"a", "b"}, ["b", "c", "d", "a"]),
        (set(), []),
        (set(), ["a"]),
    ]
    assert measure(rows) == {
        "answerable": 2,
        "complete_at_3": 1,
        "misses": 1,
        "unanswerable": 2,
        "false_positives": 1,
    }


def test_practice_reproducible_and_isolated(monkeypatch):
    original = Path.open

    def guarded(path, *args, **kwargs):
        if path.name == "final.json" or "private_notes" in path.parts:
            pytest.fail("Access outside the practice split")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    first = practice_report()
    assert first == practice_report()
    assert len(first["cases"]) == 14
    for method in ("keyword", "phrase"):
        assert first[method]["answerable"] == 11
        assert first[method]["unanswerable"] == 3
        assert first[method]["identical_runs"] == 14
        for row in first["cases"]:
            assert len(row[method]) <= 3
            assert all(hit["score"] > 0 for hit in row[method])


def test_cli_reproduces_frozen_report(capsys):
    runpy.run_module("evaluate", run_name="__main__")
    snapshot = evaluate.ROOT / "baseline" / "practice-results.json"
    assert json.loads(capsys.readouterr().out) == json.loads(
        snapshot.read_text("utf-8")
    )


def test_rejects_shifted_practice_source(tmp_path, monkeypatch):
    cases = json.loads(evaluate.PRACTICE.read_text("utf-8"))
    cases[0]["evidence"][0]["heading"] = "Wrong heading"
    practice = tmp_path / "practice.json"
    practice.write_text(json.dumps(cases), encoding="utf-8")
    monkeypatch.setattr(evaluate, "PRACTICE", practice)
    with pytest.raises(ValueError, match="Source mismatch in P01"):
        practice_report()
