"""Paired development evaluation. Only actual note passages reach the model."""

import json
import sqlite3
from collections import Counter
from time import perf_counter

import answers
from compare import open_index
from experiments import (
    dataset_hash,
    development_data,
    digest,
    environment,
    latencies,
    rate,
    retrieval_scores,
)
from pipeline import answer
from refusal import REFUSAL
from retrieval import ROOT

ARMS = ("retrieved", "oracle")
DECISIONS = (
    "correct",
    "partial",
    "incorrect",
    "false_refusal",
    "correct_refusal",
    "unsupported",
    "error",
    "unknown",
)
FAILURES = (
    "none",
    "retrieval",
    "ranking",
    "context_selection",
    "generation",
    "citation_verification",
    "infrastructure",
    "unknown",
)


def labels(cases, sources, phrases):
    result = {}
    for c in cases:
        case = c["id"]
        ids = [e["id"] for e in c["evidence"]]
        facts = dict(zip(ids, phrases.get(case, []), strict=True))
        if (
            case in result
            or len(facts) != len(ids)
            or any(
                not answers.contains_answer(sources[pid].text, v)
                for pid, v in facts.items()
            )
        ):
            raise ValueError(f"Stale label for {case}")
        result[case] = facts
    return result


def citation(c, refs):
    return {
        "id": c.paragraph.id,
        "answer": c.answer,
        "quote": c.quote,
        "source_valid": any(p == c.paragraph for p, _ in refs),
        "exact_quote": (c.paragraph, c.quote) in refs
        and answers.contains_answer(c.quote, c.answer),
        "semantic_support": None,
    }


def arm(
    question, passages, facts, index, *, candidates=None, retrieval_ms=None, **options
):
    start = perf_counter()
    result = answer(question, passages, index, **options)
    timings = result.timings
    timings["total"] = (perf_counter() - start) * 1000
    if retrieval_ms is not None:
        timings["retrieval"] = retrieval_ms
        timings["total"] += retrieval_ms
    required = set(facts)
    retained = {
        p.id
        for p, s in result.refs
        if p.id in facts and answers.contains_answer(s, facts[p.id])
    }
    found = {p.id for p in passages} & required
    matched = [
        c.paragraph.id
        for c in result.displayed
        if c.paragraph.id in facts
        and answers.contains_answer(c.answer, facts[c.paragraph.id])
    ]
    if result.error:
        outcome = result.error
    elif not result.displayed:
        outcome = "false_refusal" if facts else "correct_refusal"
    elif not facts:
        outcome = "unsupported"
    elif set(matched) == required and len(matched) == len(result.displayed):
        outcome = "reference_match"
    else:
        outcome = "partial_match" if matched else "no_match"
    # Keep outcome separate. Missing a phrase is insufficient to judge a paraphrase.
    if candidates is not None and not required.issubset(candidates):
        stage = "retrieval"
    elif candidates is not None and found != required:
        stage = "ranking"
    elif retained != required:
        stage = "context_selection"
    elif result.error:
        stage = "infrastructure"
    elif outcome == "correct_refusal":
        stage = "none"
    elif outcome == "unsupported" or (facts and not result.raw):
        stage = "generation"
    elif not result.displayed:
        stage = (
            "citation_verification"
            if result.draft or any("source" in c for c in result.raw)
            else "generation"
        )
    else:
        stage = "unknown"
    return {
        "first_failure": stage,
        "outcome": outcome,
        "passages": [p.id for p in passages],
        "sentences": [
            {"id": p.id, "text": s, "heading": answers.source_heading(p)}
            for p, s in result.refs
        ],
        "context_chars": sum(len(s) for _, s in result.refs),
        "context_tokens": None,
        "retained": sorted(retained),
        "lost": sorted(found - retained),
        "matched": sorted(set(matched)),
        "raw": result.raw,
        "draft": [citation(c, result.refs) for c in result.draft],
        "displayed": [citation(c, result.refs) for c in result.displayed],
        "response": None
        if result.error
        else ([c.answer for c in result.displayed] or REFUSAL),
        "latency_ms": timings,
    }


def summary(rows, mode):
    arms = [r[mode] for r in rows]
    n = sum(bool(r["required"]) for r in rows)
    total = sum(len(r["required"]) for r in rows)
    counts = Counter(a["outcome"] for a in arms)
    claims = [c for a in arms for c in a["displayed"]]
    draft = [c for a in arms for c in a["draft"]]
    valid = lambda cs: rate(sum(c["exact_quote"] for c in cs), len(cs))
    return {
        "outcomes": dict(counts),
        "stages": dict(Counter(a["first_failure"] for a in arms)),
        "complete_context": rate(
            sum(
                bool(r["required"]) and set(r["required"]) == set(r[mode]["retained"])
                for r in rows
            ),
            n,
        ),
        "coverage": rate(sum(len(a["retained"]) for a in arms), total),
        "lost_during_preparation": rate(
            sum(len(a["lost"]) for a in arms),
            sum(
                len(set(a["passages"]) & set(r["required"]))
                for a, r in zip(arms, rows, strict=True)
            ),
        ),
        "reference_match": rate(counts["reference_match"], n),
        "matched_facts": rate(sum(len(a["matched"]) for a in arms), total),
        "false_refusals": rate(counts["false_refusal"], n),
        "correct_refusals": rate(counts["correct_refusal"], len(arms) - n),
        "unsupported_on_absent": rate(counts["unsupported"], len(arms) - n),
        "timeouts": rate(counts["timeout"], len(arms)),
        "errors": rate(counts["model_error"] + counts["timeout"], len(arms)),
        "draft_exact_quotes": valid(draft),
        "displayed_exact_quotes": valid(claims),
        "valid_sources": rate(sum(c["source_valid"] for c in claims), len(claims)),
        "citation_coverage": rate(sum(bool(c["quote"]) for c in claims), len(claims)),
        "semantic_correct": None,
        "semantic_support": None,
        "latency_ms": latencies([a["latency_ms"] for a in arms]),
    }


def evaluate(split, method="keyword", model=answers.MODEL, nearby=False, repair=False):
    paragraphs, cases = development_data(split)
    index = {p.id: p for p in paragraphs}
    key = ROOT / "evaluation" / "development-phrases.json"
    if key.is_symlink():
        raise ValueError("Linked label file.")
    targets = labels(cases, index, json.loads(key.read_text("utf8")))
    options = {"model": model, "nearby": nearby, "repair": repair}
    rows = []
    start = perf_counter()
    with open_index(method, paragraphs) as search:
        build = (perf_counter() - start) * 1000
        for case in cases:
            q = case["question"]
            facts = targets[case["id"]]
            start = perf_counter()
            try:
                hits = search.search(q, limit=len(index))
            except (OSError, RuntimeError, sqlite3.Error):
                hits = None
            elapsed = (perf_counter() - start) * 1000
            candidates = [h.paragraph.id for h in hits or []]
            ps = [index[pid] for pid in candidates[:3]]
            if hits is None:
                normal = arm(q, [], facts, index, retrieval_ms=elapsed, **options)
                normal.update(
                    first_failure="infrastructure", response=None, outcome="model_error"
                )
            else:
                normal = arm(
                    q,
                    ps,
                    facts,
                    index,
                    candidates=candidates,
                    retrieval_ms=elapsed,
                    **options,
                )
            oracle = [p for p in ps if p.id in facts] + [
                index[pid] for pid in facts if index[pid] not in ps
            ]
            rows.append(
                {
                    "id": case["id"],
                    "kind": case["kind"],
                    "question": q,
                    "expected": case["answer"],
                    "required": list(facts),
                    "phrases": facts,
                    "evidence": {pid: index[pid].text for pid in facts},
                    "ranked": candidates[:3],
                    "candidates": candidates,
                    "retrieved": normal,
                    "oracle": arm(q, oracle, facts, index, **options),
                }
            )
    return {
        "split": split,
        "dataset_sha256": dataset_hash(paragraphs, cases),
        "labels_sha256": digest(targets),
        "environment": environment(),
        "method": method,
        **options,
        "generation": answers.generation_options(nearby or model == "llama3.2"),
        "build_ms": build,
        "summary": {
            "retrieval": retrieval_scores(rows),
            **{a: summary(rows, a) for a in ARMS},
        },
        "rows": rows,
    }


def review_rows(report, *, modes=ARMS):
    return [
        {
            "id": r["id"],
            "mode": mode,
            "question": r["question"],
            "expected": r["expected"],
            "evidence": r["evidence"],
            "actual": r[mode]["response"],
            "citations": r[mode]["displayed"],
            "decision": None,
            "failure": None,
            "supported_claims": None,
            "notes": "",
        }
        for r in report["rows"]
        for mode in modes
    ]


def grade(report, reviews, *, modes=ARMS):
    for original, row in zip(review_rows(report, modes=modes), reviews, strict=True):
        if any(
            row.get(k) != v
            for k, v in original.items()
            if k not in {"decision", "failure", "notes", "supported_claims"}
        ):
            raise ValueError("Review does not match this run.")
        if row["decision"] is None:
            continue
        if row["decision"] not in DECISIONS or row["failure"] not in FAILURES:
            raise ValueError("Unknown decision or failure.")
        if row["actual"] is None:
            allowed = {"error", "unknown"}
        elif row["actual"] == REFUSAL:
            allowed = {
                "false_refusal" if row["evidence"] else "correct_refusal",
                "unknown",
            }
        elif row["evidence"]:
            allowed = {"correct", "partial", "incorrect", "unsupported", "unknown"}
        else:
            allowed = {"unsupported", "unknown"}
        if row["decision"] not in allowed:
            raise ValueError(
                "Decision conflicts with the displayed response or answerability."
            )
        k = row["supported_claims"]
        if row["citations"] and (
            type(k) is not int or not 0 <= k <= len(row["citations"])
        ):
            raise ValueError("Count supported claims for each answer.")
        if row["decision"] == "correct" and k != len(row["citations"]):
            raise ValueError("A correct answer requires support for all claims.")
    scores = {}
    for mode in modes:
        done = [r for r in reviews if r["mode"] == mode and r["decision"]]
        answerable = sum(bool(r["evidence"]) for r in done)
        denominators = {
            "correct_refusal": len(done) - answerable,
            **{
                k: answerable
                for k in ("correct", "partial", "incorrect", "false_refusal")
            },
        }
        claims = sum(len(r["citations"]) for r in done)
        supported = sum(r["supported_claims"] for r in done if r["citations"])
        scores[mode] = {
            "reviewed": len(done),
            "reviewed_answerable": answerable,
            "reviewed_absent": len(done) - answerable,
            "pending": len(report["rows"]) - len(done),
            **{
                k: rate(
                    sum(r["decision"] == k for r in done),
                    denominators.get(k, len(done)),
                )
                if done
                else None
                for k in DECISIONS
            },
            "claim_support": rate(supported, claims),
            "unsupported_claims": claims - supported if claims else None,
            "failures": dict(Counter(r["failure"] for r in done)),
        }
    return scores
