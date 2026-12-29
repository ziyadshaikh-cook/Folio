"""Conservative local checks for extractive answers, not a truth classifier."""

import re

from answers import NUMBER, Claim, contains_answer, source_heading, sources
from retrieval import Paragraph, words

REFUSAL = "not in the notes"
CODE = re.compile(r"\b[a-z]+-\d+\b", re.IGNORECASE)
COMMON = words(
    "a an the who what which how when where why can could did do does has have is are "
    "was were would will should must i my we our they you your it he his she her for "
    "of on in at by from to as and or this that there be with about"
)


def _distinct_parts(question: str, first: Claim, second: Claim) -> bool:
    """Require separate question parts with a clue exclusive to each quote."""
    excluded = COMMON | words(first.answer) | words(second.answer)
    parts = [
        words(part) - excluded
        for part in re.split(r"\band\b|\?", question.lower())
        if part.strip()
    ]
    first_terms, second_terms = words(first.quote), words(second.quote)
    first_only = first_terms - second_terms
    second_only = second_terms - first_terms
    return any(
        (left - right) & first_only and (right - left) & second_only
        for left in parts
        for right in parts
    )


def verify(
    question: str, passages: list[Paragraph], claims: list[Claim], *, refs=None
) -> list[Claim]:
    """Withhold the whole draft if any claim cannot be linked to supplied text."""
    allowed = set(sources(question, passages) if refs is None else refs)
    topics = words(question) - COMMON
    evidence = set()
    numeric_answers = {}
    for claim in claims:
        if (claim.paragraph, claim.quote) not in allowed:
            return []
        answer = claim.answer.strip().casefold()
        if not words(answer) or answer == REFUSAL:
            return []
        if not contains_answer(claim.quote, answer):
            return []
        context = source_heading(claim.paragraph) + "\n" + claim.quote
        terms = words(context)
        shared = sum(t in terms or t + "s" in terms for t in topics)
        if not topics or shared < min(2, len(topics)):
            return []
        # Conflicting values for the same label (e.g. two different room
        # numbers) need a reader to resolve them.
        if any(ch.isdigit() for ch in answer):
            label = NUMBER.sub("#", answer)
            previous = numeric_answers.setdefault(label, [])
            for other in previous:
                if other.answer.strip().casefold() != answer and not _distinct_parts(
                    question, other, claim
                ):
                    return []
            previous.append(claim)
        evidence.update(CODE.findall(context.casefold()))
    if not set(CODE.findall(question.casefold())).issubset(evidence):
        return []
    return list(dict.fromkeys(claims))
