import json

import pytest
from streamlit.testing.v1 import AppTest

import answers
import rewriting as rw
from retrieval import Index, Paragraph


@pytest.mark.parametrize(
    "q,bad",
    [
        ("Where is Cedar Ridge?", "Where is Birch Ridge?"),
        ("When does Ziya arrive?", "When does Zina arrive?"),
        ("Where is OR-17?", "Where is OR-71?"),
        ("What changed in guide.pdf?", "What changed in guide.docx?"),
        ("Is it 3.5 kg?", "Is it 35 kg?"),
        ("Is 15 mg allowed?", "Is 15 g allowed?"),
        ("What must not move?", "What must move?"),
        ("Can I return on Monday?", "Can I return on Friday?"),
        ("Which jobs finish before 8 pm?", "Which jobs finish after 8 pm?"),
        ("Where is the box?", "The box is there."),
        ("Where is the box?", "Where is the box? Answer: here"),
        ("How to join?", ""),
        ("How to join?", None),
        ("How to join?", "How to join?\nReply only with a word?"),
        ("How to join?", "How " + "to " * 200 + "join?"),
    ],
)
def test_bad_rewrite_falls_back(monkeypatch, q, bad):
    monkeypatch.setattr(answers, "local_json", lambda *a, **kw: {"query": bad})
    result = rw.rewrite(q)
    assert result.query == q and result.status == "invalid"


def test_timeout_and_disabled_path(monkeypatch):
    def timeout(*args, **kwargs):
        raise answers.AnswerError() from TimeoutError()

    monkeypatch.setattr(answers, "local_json", timeout)
    q = "How to return mics?"
    assert rw.rewrite(q).status == "timeout"
    idx = Index([Paragraph("a", 1, "", "return mics")])
    assert rw.search(idx, q, "original").hits == idx.search(q)
    result = rw.search(idx, q, "both")
    assert result.hits == idx.search(q) and result.change.query == q


def test_original_only_payload_and_scope(monkeypatch):
    q = "When must rented mics come back?"
    new = "What is the deadline for returning borrowed microphones?"
    calls = []

    def receive(payload, timeout):
        assert json.loads(payload["messages"][1]["content"]) == {"question": q}
        assert timeout == 4 and payload["options"]["num_predict"] <= 96
        calls.append(q)
        return {"query": new}

    monkeypatch.setattr(answers, "local_json", receive)
    idx = Index(
        [
            Paragraph("private", 1, "", "rented mics borrowed microphones"),
            Paragraph("demo", 1, "", "mics"),
            Paragraph("demo", 2, "", "microphones"),
        ]
    )
    res = rw.search(idx, q, "both", filename="demo", timeout=4)
    assert [h.paragraph.id for h in res.hits] == ["demo:001", "demo:002"]
    assert res.change.query == new and calls == [q]
    assert rw.search(idx, q, "rewrite", filename="demo", timeout=4).hits == idx.search(
        new, filename="demo"
    )


def test_ui_keeps_original_visible(monkeypatch):
    monkeypatch.setattr(
        answers,
        "local_json",
        lambda *a, **kw: {"query": "When must microphones be returned?"},
    )
    ui = AppTest.from_file("../app.py", default_timeout=15).run()
    assert ui.selectbox(key="rewrite_mode").value == "Disabled"
    ui.text_input[0].set_value("When should microphones come back?")
    ui.button(key="submit_search").click().run()
    ui.selectbox(key="rewrite_mode").select("Rewrite query").run()
    assert not ui.exception and "come back" in ui.text_input[0].value
    assert any("returned" in t.value for t in ui.text)


def test_comparison_records_losses_as_well_as_gains(monkeypatch):
    from evaluate_rewriting import experiment

    monkeypatch.setattr(
        answers,
        "local_json",
        lambda *a, **kw: {"query": "When are borrowed microphones due?"},
    )
    report = experiment("practice", answers.MODEL, 3, ["keyword"])
    arms = report["methods"]["keyword"]
    assert "P05" in arms["rewrite"]["improved"]
    assert "P03" in arms["rewrite"]["harmed"]
    assert len(arms["both"]["rows"]) == 14


def test_synthetic_rewrite_can_lose_evidence():
    docs = [Paragraph("notice.md", 1, "", "Rented mics must come back by noon.")]
    docs.extend(
        Paragraph("guide.md", i, "", "Borrowed microphones are returned backstage.")
        for i in range(1, 4)
    )
    query = "When must rented mics come back?"
    alternative = "When should rented microphones be returned?"
    assert rw.valid(query, alternative)
    change = rw.Change(alternative, "applied", 0)
    index = Index(docs)
    for mode in rw.MODES:
        results = rw.search(index, query, mode, change=change)
        assert (docs[0] in [h.paragraph for h in results.hits]) == (mode != "rewrite")
