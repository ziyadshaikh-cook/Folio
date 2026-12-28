"""Build bounded sentence windows around the first three search results."""

import re
from dataclasses import dataclass
from itertools import zip_longest

from protection import evidence_text
from retrieval import Paragraph, words


@dataclass(frozen=True)
class JoinedParagraph(Paragraph):
    end_number: int = 0


def window_sources(question, hits, index, *, per_hit=6):
    selected = []
    terms = words(question)
    for hit in hits[:3]:
        candidates = []
        for n in range(hit.number - 1, hit.number + 2):
            p = index.get(f"{hit.filename}:{n:03d}")
            if p is None or p.page != hit.page:
                continue
            pieces = re.split(r"(?<=[.!?])\s+", p.text.strip())
            for j, piece in enumerate(pieces):
                if not piece:
                    continue
                if j == 0 and candidates and p.page is not None:
                    last, previous = candidates[-1]
                    if (
                        getattr(last, "end_number", last.number) + 1 == n
                        and last.heading == p.heading
                        and evidence_text(previous)
                        and evidence_text(piece)
                        and not re.search(r"[.!?:;”’]$", previous)
                        and (piece[0].islower() or piece[0].isdigit())
                    ):
                        piece = previous + " " + piece
                        candidates[-1] = (
                            JoinedParagraph(
                                p.filename, last.number, p.heading, piece, p.page, n
                            ),
                            piece,
                        )
                        continue
                candidates.append((p, piece))
        candidates = [
            (p, s) for p, s in candidates if len(s) <= 900 and evidence_text(s)
        ]
        candidates.sort(key=lambda pair: -len(terms & words(pair[1])))
        selected.append(candidates[:per_hit])
    refs = []
    budget = 4500
    interleaved = (pair for row in zip_longest(*selected) for pair in row if pair)
    for p, s in dict.fromkeys(interleaved):
        cost = len(s) + len(p.heading[:100]) + 48
        if cost <= budget:
            refs.append((p, s))
            budget -= cost
    return refs
