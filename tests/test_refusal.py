import pytest

from answers import Claim
from retrieval import Paragraph


@pytest.fixture
def source():
    return Paragraph("library.md", 1, "Desk hours", "The library closes at noon.")


def test_cited_quote_and_real_source_required(source):
    from refusal import verify

    question = "When does the library close?"
    draft = Claim("Noon", source, source.text)
    assert verify(question, [source], [draft]) == [draft]
    assert not verify(question, [], [draft])
    assert not verify(question, [source], [])
    fake = Paragraph(source.filename, 1, source.heading, "Library closes late.")
    assert not verify(question, [source], [Claim("late", fake, fake.text)])
    fake_quote = Claim("noon", source, "At noon.")
    assert not verify(question, [source], [draft, fake_quote])


def test_unrelated_quote_or_unsupported_answer_is_rejected(source):
    from refusal import verify

    real = Claim("noon", source, source.text)
    assert not verify("Who sells hiking boots?", [source], [real])
    wrong = Claim("Monday", source, source.text)
    assert not verify("Library hours?", [source], [wrong])


@pytest.mark.parametrize("answer", ["1", "10", "21", " ", "none", "not in the notes"])
def test_never_accept_fragments_of_numbers_or_empty_claims(answer):
    from refusal import verify

    p = Paragraph("a", 1, "Classes", "Class starts in room 210.")
    assert not verify("Which room?", [p], [Claim(answer, p, p.text)])


def test_wrong_policy_and_out_of_scope_sources_fail_closed(source):
    from refusal import verify

    p = Paragraph("b", 1, "AB-42", "The library closes at six.")
    c = Claim("six", p, p.text)
    assert not verify("When does AB-24 close the library?", [p], [c])
    assert not verify("When does the library close?", [source, p], [c])


def test_two_conflicting_values_and_repeated_claims():
    from refusal import verify

    a = Paragraph("a", 1, "Hall", "The key opens room 4.")
    b = Paragraph("a", 2, "Hall", "The key opens room 7.")
    first = Claim("room 4", a, a.text)
    second = Claim("room 7", b, b.text)
    question = "Which room and key?"
    assert verify(question, [a, b], [first, first]) == [first]
    assert not verify(question, [a, b], [first, second])
    assert not verify("Does the key open room 4 and room 7?", [a, b], [first, second])


def test_two_room_assignments_need_distinct_subjects_in_the_question_and_quotes():
    from refusal import verify

    docs = [
        Paragraph("a", 1, "Classes", "Monday classes meet in room 4."),
        Paragraph("a", 2, "Classes", "Friday classes meet in room 7."),
    ]
    claims = [Claim(room, p, p.text) for room, p in zip(("room 4", "room 7"), docs)]
    question = "Which rooms are used for Monday classes and Friday classes?"
    assert verify(question, docs, claims) == claims
    assert not verify(
        "Which rooms are used for Monday classes and Monday classes?", docs, claims
    )


@pytest.mark.parametrize(
    ("value", "fragment"),
    [
        ("2.5", "5"),
        ("2.5", "2"),
        ("-5", "5"),
        ("+5", "5"),
        ("−5", "5"),
        ("1,250", "250"),
        ("1,250", "1"),
        ("1 250", "250"),
        ("1\u202f250", "250"),
        ("2e-5", "5"),
        (".75", "75"),
    ],
)
def test_measurements_must_match_complete_values(value, fragment):
    from refusal import verify

    p = Paragraph("a", 1, "", f"The cable length is {value} metres.")
    q = "What is the cable length?"
    partial = fragment + (" metres" if value.endswith(fragment) else "")
    assert not verify(q, [p], [Claim(partial, p, p.text)])
    whole = Claim(value + " metres", p, p.text)
    assert verify(q, [p], [whole]) == [whole]


def test_refusal_in_ui_keeps_evidence(monkeypatch):
    from streamlit.testing.v1 import AppTest

    import answers

    monkeypatch.setattr(answers, "draft", lambda query, passages, **kwargs: [])
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.button[1].click().run()
    assert not app.exception and app.info[0].value == "not in the notes"
    assert any("Top passages" in item.proto.body for item in app.get("html"))
