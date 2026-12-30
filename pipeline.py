"""Run the same context, drafting and refusal checks in every client."""

from dataclasses import dataclass
from time import perf_counter

import answers
from answer_context import window_sources
from refusal import verify
from retrieval import Paragraph


@dataclass
class Answer:
    refs: list[tuple[Paragraph, str]]
    raw: list[dict]
    draft: list[answers.Claim]
    displayed: list[answers.Claim]
    timings: dict[str, float]
    error: str | None = None


def answer(
    question,
    passages,
    index,
    *,
    model=answers.MODEL,
    nearby=False,
    repair=False,
    generate=None,
):
    start = perf_counter()
    refs = (
        window_sources(question, passages, index)
        if nearby
        else answers.sources(question, passages)
    )
    prepared = perf_counter()
    timings = {"context": (prepared - start) * 1000}
    raw = []
    if not refs:
        return Answer(refs, raw, [], [], timings)
    try:
        proposals = (generate or answers.draft)(
            question,
            passages,
            refs=refs,
            model=model,
            auto_device=nearby or model == "llama3.2",
            repair=repair,
            raw_out=raw,
        )
    except answers.AnswerError as exc:
        timings["generation"] = (perf_counter() - prepared) * 1000
        error = "timeout" if isinstance(exc.__cause__, TimeoutError) else "model_error"
        return Answer(refs, raw, [], [], timings, error)
    generated = perf_counter()
    timings["generation"] = (generated - prepared) * 1000
    displayed = verify(question, passages, proposals, refs=refs)
    timings["verification"] = (perf_counter() - generated) * 1000
    return Answer(refs, raw, proposals, displayed, timings)
