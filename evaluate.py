"""Benchmark only the fictional practice set. No configurable data paths."""

from collections.abc import Iterable

from retrieval import TOP_K


def measure(rows: Iterable[tuple[set[str], list[str]]]) -> dict[str, int]:
    answerable = complete = absent = false_positives = 0
    for required, ranked in rows:
        if required:
            answerable += 1
            complete += required.issubset(ranked[:TOP_K])
        else:
            absent += 1
            false_positives += bool(ranked)
    return {
        "answerable": answerable,
        "complete_at_3": complete,
        "misses": answerable - complete,
        "unanswerable": absent,
        "false_positives": false_positives,
    }
