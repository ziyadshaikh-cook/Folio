"""The release runner is exercised only on fictional practice data."""

import json
from pathlib import Path

import pytest

import answers
import release_runner as runner


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    original = Path.open

    def guarded(path, *args, **kwargs):
        assert path.name != "final.json" and "private_notes" not in path.parts
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    monkeypatch.setattr(runner.exp, "REPORTS", tmp_path / "reports" / "v2")
    monkeypatch.setattr(runner, "OUTPUT", runner.exp.REPORTS / "release-runs")
    monkeypatch.setattr(answers, "chat", lambda payload: [])
    monkeypatch.setattr(runner, "model_info", lambda: runner.lock()["ollama"])


@pytest.mark.parametrize(
    "args", [[], ["--final"], ["--practice", "--final"], ["--fin"]]
)
def test_no_implicit_authorization(args, monkeypatch):
    monkeypatch.setenv("CI", "true")
    with pytest.raises(SystemExit):
        runner.main(args)
    assert not runner.OUTPUT.exists()


def test_refuse_wrong_confirmation(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(runner.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "no")
    with pytest.raises(SystemExit):
        runner.main(["--final"])
    assert not runner.OUTPUT.exists()


def test_release_lock_rejects_post_release_sources():
    assert runner.exp.environment()["source_sha256"] != runner.lock()["source_sha256"]
    with pytest.raises(ValueError, match="freeze mismatch"):
        runner.main(["--practice"])
    assert not runner.OUTPUT.exists()


@pytest.fixture
def practice_lock(monkeypatch):
    # Freeze the current sources for these isolated practice tests only.
    lock = runner.lock()
    lock["source_sha256"] = runner.exp.environment()["source_sha256"]
    monkeypatch.setattr(runner, "lock", lambda: lock)


def test_practice_pass_uses_only_normal_search(monkeypatch, capsys, practice_lock):
    seen = []

    def respond(payload):
        msg = json.loads(payload["messages"][1]["content"])
        assert set(msg) == {"question", "notes"}
        seen.append(msg["question"])
        if msg["question"] == "When does the archive backup run?":
            return [{"source": 1, "answer": "every Friday at midnight"}]
        return []

    monkeypatch.setattr(answers, "chat", respond)
    assert runner.main(["--practice"]) == 0
    assert "microphone" not in capsys.readouterr().out
    path = next(runner.OUTPUT.iterdir())
    scores = json.loads((path / "scores.json").read_bytes())
    assert scores["retrieval"]["complete_at_3"]["numerator"] == 7
    assert scores["correct_refusals"]["numerator"] == 3
    assert scores["false_refusals"]["numerator"] == 10
    assert 0 < len(seen) == len(set(seen)) <= 14
    review = json.loads((path / "review.json").read_bytes())
    assert len(review) == 14 and all(r["decision"] is None for r in review)
    assert review[2]["citations"][0]["id"] == "archive.md:007"
    review[2].update(decision="correct", failure="none", supported_claims=1)
    (path / "review.json").write_text(json.dumps(review), encoding="utf8")
    monkeypatch.setattr(
        answers, "chat", lambda p: pytest.fail("Offline grade called model")
    )
    assert runner.main(["--grade", path.name]) == 0
    scores = json.loads(capsys.readouterr().out)["retrieved"]
    assert scores["pending"] == 13 and scores["correct"]["numerator"] == 1
    with pytest.raises(ValueError):
        runner.grade_saved("../other")


def test_model_failure_cannot_score_as_refusal(monkeypatch, practice_lock):
    def fail(payload):
        raise answers.AnswerError("offline")

    monkeypatch.setattr(answers, "chat", fail)
    with pytest.raises(RuntimeError, match="503"):
        runner.main(["--practice"])
    assert not list(runner.OUTPUT.glob("*/scores.json"))


def test_freeze_and_repeat_guard(monkeypatch, practice_lock):
    monkeypatch.setattr(runner, "model_info", lambda: {"digest": "changed"})
    with pytest.raises(ValueError, match="freeze"):
        runner.main(["--practice"])
    assert not runner.OUTPUT.exists()
    runner.reserve(True)
    with pytest.raises(FileExistsError):
        runner.reserve(True)


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [{}],
        [1],
        [{"id": "x", "question": "q", "answer": "a", "evidence": [{"id": "missing"}]}],
    ],
)
def test_invalid_key_rejected(bad):
    with pytest.raises(ValueError):
        runner.validate(bad, {})
