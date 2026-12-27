"""Conservative local checks for extractive answers, not a truth classifier."""

import re

from answers import Claim, source_heading, sources
from retrieval import Paragraph, words

REFUSAL = "not in the notes"
CODE = re.compile(r"\b[a-z]+-\d+\b", re.IGNORECASE)
COMMON = words(
    "a an the who what which how when where why can could did do does has have is are "
    "was were would will should must i my we our they you your it he his she her for "
    "of on in at by from to as and or this that there be with about"
)


def verify(
    question: str, passages: list[Paragraph], claims: list[Claim]
) -> list[Claim]:
    """Withhold the whole draft if any claim cannot be linked to supplied text."""
    allowed = set(sources(question, passages))
    topics = words(question) - COMMON
    evidence = set()
    numeric_answers = {}
    for claim in claims:
        if (claim.paragraph, claim.quote) not in allowed:
            return []
        answer = claim.answer.strip().casefold()
        if not words(answer) or answer == REFUSAL:
            return []
        if not re.search(
            r"(?<!\w)" + re.escape(answer) + r"(?!\w)", claim.quote.casefold()
        ):
            return []
        context = source_heading(claim.paragraph) + "\n" + claim.quote
        terms = words(context)
        shared = sum(t in terms or t + "s" in terms for t in topics)
        if not topics or shared < min(2, len(topics)):
            return []
        # Conflicting values for the same label (e.g. two different room
        # numbers) need a reader to resolve them.
        if any(ch.isdigit() for ch in answer):
            label = re.sub(r"\d+", "#", answer)
            if numeric_answers.setdefault(label, answer) != answer:
                return []
        evidence.update(CODE.findall(context.casefold()))
    if not set(CODE.findall(question.casefold())).issubset(evidence):
        return []
    return list(dict.fromkeys(claims))
