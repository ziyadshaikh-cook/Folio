"""Compare all modes on the same local paraphrases. No persistence in live search."""

import argparse
from collections import Counter
from dataclasses import asdict

import answers
import rewriting
from compare import METHODS, SPLITS, open_index
from experiments import (
    dataset_hash,
    development_data,
    directory,
    distribution,
    environment,
    retrieval_scores,
    write,
)


def complete(row):
    return bool(row["required"]) and set(row["required"]).issubset(row["ranked"])


def compare_modes(index, cases, changes):
    results = {}
    for mode in rewriting.MODES:
        rows = []
        for case, change in zip(cases, changes, strict=True):
            res = rewriting.search(index, case["question"], mode, change=change)
            rows.append(
                {
                    "id": case["id"],
                    "kind": case["kind"],
                    "required": [p["id"] for p in case["evidence"]],
                    "ranked": [h.paragraph.id for h in res.hits],
                    "retrieval_ms": res.retrieval_ms,
                    "total_ms": res.retrieval_ms + res.change.ms,
                }
            )
        baseline = results.get("original", {}).get("rows", rows)
        pairs = list(zip(baseline, rows, strict=True))
        results[mode] = {
            "overall": retrieval_scores(rows),
            "by_kind": {
                k: retrieval_scores([r for r in rows if r["kind"] == k])
                for k in sorted({r["kind"] for r in rows})
            },
            "improved": [r["id"] for b, r in pairs if complete(r) and not complete(b)],
            "harmed": [r["id"] for b, r in pairs if complete(b) and not complete(r)],
            "total_ms": distribution(r["total_ms"] for r in rows),
            "rows": rows,
        }
    return results


def experiment(split, model, timeout, methods):
    paragraphs, cases = development_data(split)
    changes = [
        rewriting.rewrite(c["question"], model=model, timeout=timeout) for c in cases
    ]
    report = {
        "split": split,
        "dataset_sha256": dataset_hash(paragraphs, cases),
        "environment": environment(),
        "model": model,
        "options": rewriting.OPTIONS,
        "prompt": rewriting.PROMPT,
        "timeout": timeout,
        "status": dict(Counter(c.status for c in changes)),
        "rewrite_ms": distribution(c.ms for c in changes),
        "queries": [
            {
                "id": case["id"],
                "original": case["question"],
                **asdict(c),
                "meaning_preserved": None if c.status == "applied" else True,
            }
            for case, c in zip(cases, changes, strict=True)
        ],
        "methods": {},
    }
    for method in methods:
        with open_index(method, paragraphs) as index:
            report["methods"][method] = compare_modes(index, cases, changes)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument(
        "--model", choices=[answers.MODEL, "llama3.2"], default=answers.MODEL
    )
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=METHODS)
    args = parser.parse_args()
    path = directory("query-rewriting", args.run)
    if path.exists():
        parser.error("Choose a new run name.")
    for split in SPLITS:
        result = experiment(split, args.model, args.timeout, args.methods)
        write(path / (split + ".json"), result)
        print(split, result["status"], flush=True)
