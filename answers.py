"""Optional local extractive answers. Only Folio assigns document citations."""

import json
import os
import re
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException

from protection import evidence_text
from retrieval import Paragraph

MODEL = "qwen2.5:0.5b"
NUMBER = re.compile(
    r"[+\-−]?(?:\d+(?:[ \u00a0\u202f]\d{3}(?!\d))*(?:[.,]\d+)*|[.,]\d+)"
    r"(?:e[+\-−]?\d+)?",
    re.IGNORECASE,
)
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
SYSTEM = (
    "Answer the question using the numbered sentences. "
    "Return the shortest exact phrase that answers it, copied from one sentence. "
    "Use its source number. For a two-part question give one claim per part. "
    "If the answer is missing return an empty claims list."
)


class AnswerError(RuntimeError):
    """The local server is unavailable or produced malformed output."""


@dataclass(frozen=True)
class Claim:
    answer: str
    paragraph: Paragraph
    quote: str


def source_heading(p: Paragraph) -> str:
    return evidence_text(p.heading[:100])


def contains_answer(quote: str, answer: str) -> bool:
    """A copied phrase may start or end only at a whole word and numeric value."""
    folded = quote.casefold()
    matches = re.finditer(r"(?<!\w)" + re.escape(answer.casefold()) + r"(?!\w)", folded)
    numbers = [n.span() for n in NUMBER.finditer(folded)]
    return any(
        not any(a < match.start() < b or a < match.end() < b for a, b in numbers)
        for match in matches
    )


def bind_claim(
    answer: str, source: int, refs: list[tuple[Paragraph, str]], *, repair: bool
) -> Claim | None:
    """Correct a sentence number only within the paragraph the model cited."""
    paragraph, quote = refs[source - 1]
    if repair and not contains_answer(quote, answer):
        matches = [
            sentence
            for p, sentence in refs
            if p == paragraph and contains_answer(sentence, answer)
        ]
        if len(matches) != 1:
            return None
        quote = matches[0]
    return Claim(answer, paragraph, quote)


def sources(question: str, passages: list[Paragraph]) -> list[tuple[Paragraph, str]]:
    """Keep the full source locally and bound the text sent to the small model."""
    # On validation the small model confused similar distractors. Give it a
    # second result only for questions with a multipart cue.
    multipart = " and " in question.lower() or question.count("?") > 1
    refs = []
    for p in passages[: 2 if multipart else 1]:
        # One lookahead character distinguishes a real sentence end at the
        # budget boundary from a clipped number, word or qualification.
        sentences = SENTENCE_BREAK.split(p.text[:1001])
        if len(p.text) > 1000:
            sentences.pop()
        refs.extend((p, s.strip()) for s in sentences if evidence_text(s.strip()))
    return refs


def local_host():
    return (
        "host.docker.internal"
        if os.getenv("FOLIO_DOCKER_DESKTOP") == "1"
        else "127.0.0.1"
    )


def local_json(payload: dict, timeout: float = 90) -> dict:
    """Connect directly to the local Ollama service."""
    conn = HTTPConnection(local_host(), 11434, timeout=timeout)
    try:
        conn.request(
            "POST",
            "/api/chat",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise AnswerError("Local model unavailable.")
        envelope = json.loads(response.read(65536))
        data = json.loads(envelope["message"]["content"])
        if not isinstance(data, dict):
            raise AnswerError("Invalid response.")
        return data
    except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
        raise AnswerError("Local answer request failed.") from exc
    finally:
        conn.close()


def chat(payload: dict) -> list:
    claims = local_json(payload).get("claims")
    if not isinstance(claims, list) or not all(isinstance(c, dict) for c in claims):
        raise AnswerError("Invalid claims.")
    return claims


def generation_options(auto_device=False):
    return {
        **({} if auto_device else {"num_gpu": 0}),
        "num_ctx": 4096 if auto_device else 2048,
        "num_predict": 160,
        "temperature": 0,
        "seed": 42,
        "num_thread": 4,
        "repeat_penalty": 1.1,
    }


def draft(
    question: str,
    passages: list[Paragraph],
    *,
    repair: bool = False,
    refs=None,
    model=MODEL,
    auto_device=False,
    raw_out=None,
) -> list[Claim]:
    if model not in (MODEL, "llama3.2"):
        raise ValueError("Unknown local answer model")
    if refs is None:
        refs = sources(question, passages)
    if not refs:
        return []
    notes = [
        {"source": i, "heading": source_heading(p), "text": text}
        for i, (p, text) in enumerate(refs, 1)
    ]
    schema = {
        "type": "object",
        "required": ["claims"],
        "properties": {
            "claims": {
                "type": "array",
                "maxItems": 2,
                "items": {
                    "type": "object",
                    "required": ["source", "answer"],
                    "properties": {
                        "source": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": len(refs),
                        },
                        "answer": {"type": "string", "maxLength": 120},
                    },
                },
            }
        },
    }
    raw = chat(
        {
            "model": model,
            "stream": False,
            "format": schema,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {
                    "role": "user",
                    "content": json.dumps(
                        {"notes": notes, "question": question}, ensure_ascii=False
                    ),
                },
            ],
            "options": generation_options(auto_device),
        }
    )
    if raw_out is not None:
        raw_out.extend(raw)
    result = []
    for item in raw[:2]:
        number, answer = item.get("source"), item.get("answer")
        if type(number) is not int or not 1 <= number <= len(refs):
            return []
        if not isinstance(answer, str) or not answer.strip():
            return []
        claim = bind_claim(answer.strip(), number, refs, repair=repair)
        if claim is None:
            return []
        result.append(claim)
    return result
