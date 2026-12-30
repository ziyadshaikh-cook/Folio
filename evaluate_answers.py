"""Paired end-to-end answer evaluation on four fictional practice questions."""

import argparse
import json
from dataclasses import asdict
from time import perf_counter

from answers import MODEL, AnswerError, contains_answer, draft, source_heading, sources
from compare import load_split
from refusal import verify
from retrieval import DEMO, Index, note_files

# Each required fact has an expected passage and an extractive answer phrase.
# P11 asks WHERE to return equipment. A correctly quoted deadline earns no credit.
FACTS = {
    "P11": {"archive.md:007": "Friday at midnight", "field.md:007": "blue locker"},
    "P03": {"archive.md:007": "Friday at midnight"},
    "P01": {"field.md:007": "noon on Monday"},
    "P12": {},
}


def evaluate_arm(question, passages, facts, model):
    refs = sources(question, passages)
    row = {
        "passages": [
            {"id": p.id, "heading": p.heading, "text": p.text} for p in passages
        ],
        "sentences": [
            {"source": i, "id": p.id, "heading": source_heading(p), "text": text}
            for i, (p, text) in enumerate(refs, 1)
        ],
        "facts_in_context": [
            phrase
            for pid, phrase in facts.items()
            if any(p.id == pid and contains_answer(text, phrase) for p, text in refs)
        ],
    }
    start = perf_counter()
    try:
        proposed = draft(
            question, passages, refs=refs, model=model, auto_device=model == "llama3.2"
        )
    except AnswerError as exc:
        return {**row, "status": "service_error", "error": str(exc)}
    accepted = verify(question, passages, proposed, refs=refs)
    citations = [
        (c.paragraph, c.quote) in refs and contains_answer(c.quote, c.answer)
        for c in proposed
    ]
    matched = {
        c.paragraph.id
        for c in accepted
        if c.paragraph.id in facts and contains_answer(c.answer, facts[c.paragraph.id])
    }
    if not accepted:
        status = "false_refusal" if facts else "correct_refusal"
    elif matched == set(facts) and all(
        c.paragraph.id in facts and contains_answer(c.answer, facts[c.paragraph.id])
        for c in accepted
    ):
        status = "correct"
    else:
        status = "partial" if matched else "wrong"
    return {
        **row,
        "status": status,
        "facts_answered": sorted(matched),
        "draft_citations_supported": citations,
        "draft": [asdict(c) for c in proposed],
        "displayed": [asdict(c) for c in accepted],
        "answer_seconds": round(perf_counter() - start, 3),
    }


def report(model):
    if {p.name for p in note_files(DEMO)} != {
        "archive.md",
        "field.md",
        "programming.md",
        "studio.txt",
        "volunteers.md",
    }:
        raise ValueError("Expected only the five fictional demo notes.")
    start = perf_counter()
    paragraphs, cases = load_split("practice")
    index = Index(paragraphs)
    setup_seconds = perf_counter() - start
    rows = []
    for case in cases:
        if case["id"] not in FACTS:
            continue
        facts = FACTS[case["id"]]
        ids = [ref["id"] for ref in case["evidence"]]
        known = [index.paragraphs[pid] for pid in ids]
        if set(ids) != facts.keys() or any(
            not contains_answer(p.text, facts[p.id]) for p in known
        ):
            raise ValueError(f"Practice evidence changed for {case['id']}")
        question = case["question"]
        start = perf_counter()
        hits = [h.paragraph for h in index.search(question)]
        search_seconds = perf_counter() - start
        # Preserve the order of shared evidence so moving a correct sentence
        # to a different prompt position does not masquerade as better retrieval.
        known = [p for p in hits if p.id in facts] + [p for p in known if p not in hits]
        rows.append(
            {
                "case": case["id"],
                "question": question,
                "expected": facts,
                "search_seconds": round(search_seconds, 6),
                "retrieved": evaluate_arm(question, hits, facts, model),
                "known": evaluate_arm(question, known, facts, model),
            }
        )
    if len(rows) != len(FACTS):
        raise ValueError("Missing practice case")
    return {
        "model": model,
        "method": "Keywords",
        "practice_load_and_index_seconds": round(setup_seconds, 6),
        "repair": False,
        "nearby": False,
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=(MODEL, "llama3.2"), default=MODEL)
    import rag_eval
    from compare import METHODS, SPLITS
    from experiments import directory, write

    parser.add_argument("--split", choices=SPLITS)
    parser.add_argument("--method", choices=METHODS, default="keyword")
    parser.add_argument("--nearby", action="store_true")
    parser.add_argument("--repair", action="store_true")
    parser.add_argument("--run")
    parser.add_argument("--grade", action="store_true")
    args = parser.parse_args()
    if args.run:
        path = directory("answers", args.run)
        if args.grade:

            def read(name):
                f = path / name
                if f.is_symlink():
                    parser.error("Linked review file.")
                return json.loads(f.read_text(encoding="utf8"))

            scores = rag_eval.grade(read("report.json"), read("review.json"))
            print(json.dumps(scores, indent=2))
            raise SystemExit(0)
        if path.exists() or not args.split:
            parser.error("Choose a new run name and a development split.")
        results = rag_eval.evaluate(
            args.split, args.method, args.model, args.nearby, args.repair
        )
        write(path / "report.json", results)
        write(path / "review.json", rag_eval.review_rows(results))
        print(json.dumps(results["summary"], indent=2))
        raise SystemExit(
            int(
                any(results["summary"][a]["errors"]["numerator"] for a in rag_eval.ARMS)
            )
        )
    if (
        args.split
        or args.grade
        or args.method != "keyword"
        or args.nearby
        or args.repair
    ):
        parser.error("Provide --run NAME for v2.")
    results = report(args.model)
    print(json.dumps(results, indent=2))
    raise SystemExit(
        int(
            any(
                row[arm]["status"] == "service_error"
                for row in results["rows"]
                for arm in ("known", "retrieved")
            )
        )
    )
