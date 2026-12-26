"""Benchmark only the fictional practice set. No configurable data paths."""

import json
from collections.abc import Iterable
from dataclasses import asdict

from retrieval import DEMO, ROOT, TOP_K, Hit, Index, load_notes

PRACTICE = ROOT / "evaluation" / "practice.json"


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


def displayed(hit: Hit) -> dict:
    # Preserve the original text-only report format.
    fields = {k: v for k, v in asdict(hit.paragraph).items() if v is not None}
    return {"id": hit.paragraph.id, **fields, "score": hit.score}


def practice_report() -> dict:
    cases = json.loads(PRACTICE.read_text(encoding="utf-8"))
    first = Index(load_notes(DEMO))
    second = Index(load_notes(DEMO))
    report = {"cases": cases}
    for method in ("keyword", "phrase"):
        identical = 0
        rows = []
        for case in cases:
            required = {ref["id"] for ref in case["evidence"]}
            for ref in case["evidence"]:
                source = first.paragraphs[ref["id"]]
                if (source.filename, source.heading) != (ref["file"], ref["heading"]):
                    raise ValueError(f"Source mismatch in {case['id']}")
            hits = first.search(case["question"], method)
            identical += hits == second.search(case["question"], method)
            rows.append((required, [hit.paragraph.id for hit in hits]))
            case[method] = [displayed(hit) for hit in hits]
        report[method] = {**measure(rows), "identical_runs": identical}
    return report


if __name__ == "__main__":
    print(json.dumps(practice_report(), indent=2))
