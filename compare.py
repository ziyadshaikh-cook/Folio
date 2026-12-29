"""Compare local retrieval methods on the practice and validation sets."""

import argparse
import json
from collections import defaultdict
from contextlib import closing, contextmanager
from math import ceil
from statistics import median
from time import perf_counter_ns

from bm25 import BM25Index
from combined import DEPTH, RRF_K, CombinedIndex
from embeddings import EmbeddingError, EmbeddingIndex
from evaluate import PRACTICE, measure
from rerank import REVISION, SHORTLIST, RerankedIndex, RerankError
from retrieval import DEMO, ROOT, TOP_K, Index, Paragraph, load_notes, note_files

VALIDATION = ROOT / "evaluation" / "validation"
SPLITS = {
    "practice": (DEMO, PRACTICE),
    "validation": (VALIDATION / "notes", VALIDATION / "questions.json"),
}
METHODS = ("keyword", "bm25", "embeddings", "combined", "reranked")
REPETITIONS = 5
VALIDATION_FILES = {
    "coursework.md",
    "fieldwork.md",
    "imaging.md",
    "loans.md",
    "logs.md",
    "requests.md",
}


def load_split(split: str) -> tuple[list[Paragraph], list[dict]]:
    folder, key = SPLITS[split]
    if (
        split == "validation"
        and {p.name for p in note_files(folder)} != VALIDATION_FILES
    ):
        raise ValueError("Expected only the six approved validation notes.")
    paragraphs = load_notes(folder)
    sources = {p.id: p for p in paragraphs}
    cases = json.loads(key.read_text(encoding="utf-8"))
    for case in cases:
        for ref in case["evidence"]:
            p = sources.get(ref["id"])
            if (
                p is None
                or p.filename != ref["file"]
                or p.heading != ref["heading"]
                or (split == "validation" and p.text != ref["quote"])
            ):
                raise ValueError(f"Source mismatch in {case['id']}")
    return paragraphs, cases


def summarize(rows: list[dict]) -> dict:
    pairs = [(set(row["required"]), row["ranked"][:TOP_K]) for row in rows]
    totals = measure(pairs)
    reciprocal = 0.0
    for required, ids in pairs:
        for rank, pid in enumerate(ids, 1):
            if pid in required:
                reciprocal += 1 / rank
                break
    n = totals["answerable"]
    return {**totals, "mrr_at_3": reciprocal / n if n else None}


@contextmanager
def open_index(method: str, paragraphs: list[Paragraph]):
    if method == "keyword":
        yield Index(paragraphs)
    elif method == "embeddings":
        yield EmbeddingIndex(paragraphs)
    elif method in {"bm25", "combined", "reranked"}:
        with closing(BM25Index(paragraphs)) as bm25:
            if method == "bm25":
                yield bm25
            else:
                combined = CombinedIndex(bm25, EmbeddingIndex(paragraphs))
                yield RerankedIndex(combined) if method == "reranked" else combined
    else:
        raise ValueError("Unknown search method")


def latency(samples: list[int]) -> dict:
    ordered = sorted(samples)
    return {
        "samples": len(ordered),
        "median": median(ordered) / 1e6,
        "p95": ordered[ceil(0.95 * len(ordered)) - 1] / 1e6,
    }


def benchmark(split: str, method: str) -> dict:
    paragraphs, cases = load_split(split)
    timings = defaultdict(list)
    start = perf_counter_ns()
    with open_index(method, paragraphs) as index:
        build = perf_counter_ns() - start
        # First pass supplies quality measurements and warms up each query.
        start = perf_counter_ns()
        first = index.search(cases[0]["question"])
        cold = perf_counter_ns() - start
        expected = [first] + [index.search(case["question"]) for case in cases[1:]]
        timed_identical = 0
        for _ in range(REPETITIONS):
            for case, reference in zip(cases, expected, strict=True):
                start = perf_counter_ns()
                hits = index.search(case["question"])
                elapsed = perf_counter_ns() - start
                timed_identical += hits == reference
                timings[case["kind"]].append(elapsed)

    with open_index(method, paragraphs) as repeat:
        identical = sum(
            repeat.search(case["question"]) == hits
            for case, hits in zip(cases, expected, strict=True)
        )
    rows = [
        {
            "id": case["id"],
            "kind": case["kind"],
            "required": [ref["id"] for ref in case["evidence"]],
            "ranked": [h.paragraph.id for h in hits],
            "scores": [h.score for h in hits],
        }
        for case, hits in zip(cases, expected, strict=True)
    ]
    report = {
        "paragraphs": len(paragraphs),
        "identical": identical,
        "timed_identical": timed_identical,
        "overall": summarize(rows),
        "by_kind": {
            kind: {
                **summarize([r for r in rows if r["kind"] == kind]),
                "timing_ms": latency(samples),
            }
            for kind, samples in timings.items()
        },
        "timing_ms": {
            **latency([t for times in timings.values() for t in times]),
            "build": build / 1e6,
            "first_query": cold / 1e6,
        },
        "rows": rows,
    }
    if isinstance(index, (CombinedIndex, RerankedIndex)):
        report["fusion"] = {"k": RRF_K, "depth": DEPTH}
    if isinstance(index, RerankedIndex):
        report["reranker"] = {"revision": REVISION, "shortlist": SHORTLIST}
        for row, hits in zip(rows, expected, strict=True):
            row["combined_ranks"] = [h.combined_rank for h in hits]
    elif isinstance(index, CombinedIndex):
        for row, hits in zip(rows, expected, strict=True):
            row["source_ranks"] = [[h.bm25_rank, h.embedding_rank] for h in hits]
    base = index.combined if isinstance(index, RerankedIndex) else index
    dense = base.embeddings if isinstance(base, CombinedIndex) else base
    if isinstance(dense, EmbeddingIndex):
        report["vector_bytes"] = dense.vector_bytes
        report["truncated_passages"] = dense.truncated
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS)
    parser.add_argument(
        "--method",
        choices=[*METHODS, "all"],
        help="Defaults to keyword and bm25. Use all to include every local model.",
    )
    args = parser.parse_args()
    splits = [args.split] if args.split else SPLITS
    methods = ["keyword", "bm25"]
    if args.method:
        methods = list(METHODS) if args.method == "all" else [args.method]
    try:
        report = {
            split: {method: benchmark(split, method) for method in methods}
            for split in splits
        }
    except (EmbeddingError, RerankError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
