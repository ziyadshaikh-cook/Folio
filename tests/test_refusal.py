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
