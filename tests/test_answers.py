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
        assert (host, port) == ("127.0.0.1", 11434)
        return conn

    monkeypatch.setattr(answers, "HTTPConnection", connect)
    return conn


def test_request_is_cpu_only_and_citations_come_from_the_app(local_chat):
    from answers import draft

    p = Paragraph("personal.pdf", 4, "Loans", "Books are due Friday.", 7)
    reply = draft("When are books due?", [p])
    assert reply[0].answer == "Friday" and reply[0].paragraph == p
    assert reply[0].quote == p.text
    assert local_chat.closed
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
