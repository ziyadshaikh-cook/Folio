import json
from pathlib import Path

import answers
from evaluate_answers import report


def test_paired_practice_only_and_wrong_attribute(monkeypatch):
    original = Path.open

    def guarded(path, *args, **kwargs):
        assert path.name != "final.json" and "private_notes" not in path.parts
        return original(path, *args, **kwargs)

    def wrong_attribute(payload):
        notes = json.loads(payload["messages"][1]["content"])["notes"]
        claims = []
        for note in notes:
            for phrase in ("Friday at midnight", "noon on Monday"):
                if phrase in note["text"]:
                    claims.append({"source": note["source"], "answer": phrase})
        return claims

    monkeypatch.setattr(Path, "open", guarded)
    monkeypatch.setattr(answers, "chat", wrong_attribute)
    rows = {r["case"]: r for r in report(answers.MODEL)["rows"]}
    assert set(rows) == {"P01", "P03", "P11", "P12"}
    p11 = rows["P11"]
    assert len(p11["retrieved"]["passages"]) == 3 and len(p11["known"]["passages"]) == 2
    assert p11["retrieved"]["sentences"] == p11["known"]["sentences"]
    for arm in ("retrieved", "known"):
        row = p11[arm]
        assert row["facts_in_context"] == ["Friday at midnight", "blue locker"]
        assert row["status"] == "partial" and row["facts_answered"] == [
            "archive.md:007"
        ]
        assert row["draft_citations_supported"] == [True, True]
        assert rows["P03"][arm]["status"] == "correct"
    assert rows["P12"]["known"]["status"] == "correct_refusal"


def test_service_failure_is_distinct_from_refusal(monkeypatch):
    def unavailable(payload):
        raise answers.AnswerError("unavailable")

    monkeypatch.setattr(answers, "chat", unavailable)
    assert report(answers.MODEL)["rows"][0]["retrieved"]["status"] == "service_error"
    monkeypatch.setattr(answers, "chat", lambda payload: [])
    assert report(answers.MODEL)["rows"][0]["retrieved"]["status"] == "false_refusal"
