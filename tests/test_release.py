"""Regression checks for scoring, replay and packaging. No real model needed."""

import ast
import json
import runpy
import sys
from pathlib import Path

import pytest

import answers
import experiments
import rag_eval
from retrieval import ROOT


def test_reviewer_cannot_credit_refusals_or_infrastructure_as_correct(monkeypatch):
    monkeypatch.setattr(answers, "chat", lambda payload: [])
    result = rag_eval.evaluate("practice")
    rows = rag_eval.review_rows(result)
    rows[0].update(decision="correct", failure="none")
    with pytest.raises(ValueError):
        rag_eval.grade(result, rows)
    rows[0].update(decision="false_refusal", failure="generation")
    absent = next(r for r in rows if r["mode"] == "retrieved" and not r["evidence"])
    absent.update(decision="correct_refusal", failure="none")
    scores = rag_eval.grade(result, rows)["retrieved"]
    assert scores["reviewed_answerable"] == 1
    assert scores["correct_refusal"]["denominator"] == 1
    assert scores["false_refusal"]["denominator"] == 1


def test_cli_writes_separate_run_and_replays_without_model(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(experiments, "REPORTS", tmp_path / "reports" / "v2")
    monkeypatch.setattr(answers, "chat", lambda p: [])

    def invoke(*args):
        monkeypatch.setattr(
            sys, "argv", ["evaluate_answers.py", "--run", "trial", *args]
        )
        with pytest.raises(SystemExit) as err:
            runpy.run_module("evaluate_answers", run_name="__main__")
        return err.value.code

    assert invoke("--split", "practice") == 0
    capsys.readouterr()
    monkeypatch.setattr(
        answers, "chat", lambda p: pytest.fail("No inference for replay")
    )
    assert invoke("--grade") == 0
    assert json.loads(capsys.readouterr().out)["retrieved"]["pending"] == 14
    assert invoke("--split", "practice") == 2
    with pytest.raises(ValueError):
        experiments.directory("answers", "../private")
    with pytest.raises(FileExistsError):
        experiments.write(experiments.REPORTS / "answers" / "trial" / "review.json", {})


def test_docker_allowlist_covers_all_local_imports():
    lines = (ROOT / ".dockerignore").read_text().splitlines()
    assert lines[0] == "**"
    allowed = {s[1:] for s in lines if s.startswith("!")}
    assert not any(
        s.startswith(("evaluation", "private_notes", ".folio-cache", "benchmarks"))
        or "*" in s
        for s in allowed
    )
    pending = ["app.py", "api.py"]
    done = set()
    while pending:
        path = pending.pop()
        if path in done:
            continue
        assert path in allowed
        done.add(path)
        for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [n.name for n in node.names]
            if isinstance(node, ast.ImportFrom):
                names = [node.module]
            pending.extend(
                f"{n}.py" for n in names if n and (ROOT / f"{n}.py").is_file()
            )


def test_unapproved_practice_document_rejected_before_any_read(monkeypatch, tmp_path):
    (tmp_path / "unexpected.md").touch()
    monkeypatch.setitem(
        experiments.SPLITS, "practice", (tmp_path, tmp_path / "key.json")
    )
    monkeypatch.setattr(
        Path, "read_text", lambda *a, **k: pytest.fail("Unapproved collection")
    )
    with pytest.raises(ValueError, match="fictional"):
        experiments.development_data("practice")


def test_ci_excludes_protected_content():
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "!/evaluation/final.json" in ci and "!/private_notes/" in ci
    assert "python -m pytest -q -rs tests" in ci
