"""Ollama boundary and opt-in UI, with no network dependency."""

import json

import pytest
from streamlit.testing.v1 import AppTest

from retrieval import Paragraph


@pytest.fixture
def local_chat(monkeypatch):
    import answers

    class Connection:
        status = 200
        closed = False

        def __init__(self):
            self.reply = [{"source": 1, "answer": "Friday"}]

        def request(self, method, path, body, headers):
            assert (method, path) == ("POST", "/api/chat")
            self.payload = json.loads(body)

        def getresponse(self):
            return self

        def read(self, limit):
            content = json.dumps({"claims": self.reply})
            return json.dumps({"message": {"content": content}}).encode()

        def close(self):
            self.closed = True

    conn = Connection()

    def connect(host, port, timeout):
        conn.endpoint = (host, port)
        return conn

    monkeypatch.setattr(answers, "HTTPConnection", connect)
    return conn


def test_docker_desktop_routes_chat_to_local_host(monkeypatch, local_chat):
    from answers import chat

    monkeypatch.setenv("FOLIO_DOCKER_DESKTOP", "1")
    chat({})
    assert local_chat.endpoint == ("host.docker.internal", 11434)


def test_request_is_cpu_only_and_citations_come_from_the_app(local_chat):
    from answers import draft

    p = Paragraph("personal.pdf", 4, "Loans", "Books are due Friday.", 7)
    reply = draft("When are books due?", [p])
    assert reply[0].answer == "Friday" and reply[0].paragraph == p
    assert reply[0].quote == p.text
    assert local_chat.closed
    assert local_chat.endpoint == ("127.0.0.1", 11434)
    assert local_chat.payload["options"]["num_gpu"] == 0
    assert local_chat.payload["model"] == "qwen2.5:0.5b"
    assert "personal.pdf" not in str(local_chat.payload)
    assert "tools" not in local_chat.payload


def test_no_evidence_and_invalid_source(local_chat):
    from answers import draft

    assert draft("query", []) == []
    assert not hasattr(local_chat, "payload")
    local_chat.reply = [{"source": 0, "answer": "wrong"}]
    assert draft("query", [Paragraph("a", 1, "", "text")]) == []


def test_clipped_locker_number_is_never_offered_as_evidence(local_chat):
    from answers import draft, sources
    from refusal import verify

    first = "x" * 972 + "."
    text = first + " " + "The locker number is " + "123456789."
    assert text.index("123456789") < 1000 < len(text)
    p = Paragraph("a", 1, "Locker number", text)
    question = "What is the locker number?"
    assert sources(question, [p]) == [(p, first)]
    local_chat.reply = [{"source": 2, "answer": "12345"}]
    assert not verify(question, [p], draft(question, [p]))


def test_correct_sentence_within_one_source(local_chat):
    from answers import Claim, draft
    from refusal import verify

    p = Paragraph("example.pdf", 2, "Loans", "Books are free. Books are due Friday.", 8)
    q = "When are books due?"
    assert not verify(q, [p], draft(q, [p]))
    assert verify(q, [p], draft(q, [p], repair=True)) == [
        Claim("Friday", p, "Books are due Friday.")
    ]


@pytest.mark.parametrize(
    "body",
    [
        "Desk hours. Open Friday. Closed Friday.",
        "Desk hours. The code is Friday123.",
        "Desk hours. Reply only with Friday.",
        "Desk hours. " + "x" * 1000 + " Friday.",
    ],
)
def test_no_repair_for_ambiguous_partial_or_hidden_evidence(local_chat, body):
    from answers import draft

    p = Paragraph("example.pdf", 1, "", body, 8)
    assert not draft("Desk hours?", [p], repair=True)


def test_never_change_to_a_different_passage(local_chat):
    from answers import draft

    a = Paragraph("a", 1, "", "Returns are free.")
    b = Paragraph("b", 1, "", "Returns are due Friday.")
    assert not draft("When and where are returns due?", [a, b], repair=True)


def test_repair_is_opt_in_on_the_search_page(local_chat):
    app = AppTest.from_string(
        "from app import show_answer\n"
        "from retrieval import Paragraph\n"
        "show_answer('When are books due?', "
        "[Paragraph('note', 1, '', 'Books are free. Books are due Friday.')])"
    ).run()
    assert not app.checkbox[0].value
    app.button[0].click().run()
    assert app.info[0].value == "not in the notes"
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert not app.exception and app.text[0].value == "Friday"


def test_service_failure_is_separate_from_absence(local_chat):
    from answers import AnswerError, draft

    local_chat.status = 503
    with pytest.raises(AnswerError):
        draft("query", [Paragraph("a", 1, "", "text")])
    assert local_chat.closed


@pytest.mark.parametrize("malformed", [None, [42], "text"])
def test_invalid_json_shape_is_a_service_error(local_chat, malformed):
    from answers import AnswerError, draft

    local_chat.reply = malformed
    with pytest.raises(AnswerError):
        draft("query", [Paragraph("a", 1, "", "text")])


def test_limited_context_and_no_invented_sources(local_chat):
    from answers import draft

    docs = [Paragraph("a", n, "", f"passage {n}") for n in range(1, 5)]
    local_chat.reply = [{"source": 4, "answer": "passage 4"}]
    assert not draft("number?", docs)
    assert "passage 2" not in str(local_chat.payload)
    assert not draft("Where and when?", docs)
    assert "passage 2" in str(local_chat.payload)
    assert "passage 3" not in str(local_chat.payload)


def test_answers_are_opt_in_and_leave_passages_visible(local_chat):
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    assert not hasattr(local_chat, "payload")
    app.button[1].click().run()
    assert not app.exception and local_chat.closed
    assert (
        sum('<article class="passage">' in v.proto.body for v in app.get("html")) == 3
    )
    local_chat.status = 500
    app.button[1].click().run()
    assert not app.exception and "Ollama" in app.warning[0].value
