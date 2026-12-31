"""Single-pass release evaluation via the local FastAPI route. No default run."""

import argparse
import json
import os
import re
import sys
from http.client import HTTPConnection, HTTPException
from importlib.metadata import version
from uuid import uuid4

from fastapi.testclient import TestClient

import answers
import experiments as exp
import rag_eval
from api import AnswerRequest, app
from evaluate import PRACTICE
from retrieval import DEMO, ROOT, TOP_K, load_notes, note_files

OUTPUT = exp.REPORTS / "release-runs"
MODES = ("retrieved",)
SETTINGS = {
    "collection": "harborlight",
    "retrieval": "keyword",
    "rewrite": "original",
    "model": "qwen2.5:0.5b",
    "nearby": False,
    "repair": False,
}


def lock():
    return json.loads((ROOT / "evaluation" / "release-lock.json").read_bytes())


def model_info():
    conn = HTTPConnection("127.0.0.1", 11434, timeout=5)
    try:
        conn.request("GET", "/api/tags")
        models = json.loads(conn.getresponse().read())["models"]
        conn.request("GET", "/api/version")
        version = json.loads(conn.getresponse().read())["version"]
    finally:
        conn.close()
    for model in models:
        if model["name"] == SETTINGS["model"]:
            return {"digest": model["digest"], "version": version}
    raise ValueError("Frozen model is unavailable.")


def snapshot(env, paragraphs):
    return {
        "settings": SETTINGS,
        "generation": answers.generation_options(),
        "top_k": TOP_K,
        "ollama": model_info(),
        "runtime": {
            name: version(name)
            for name in ("fastapi", "starlette", "httpx2", "pydantic")
        },
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "source_sha256": env["source_sha256"],
        "corpus_sha256": exp.dataset_hash(paragraphs, []),
        "rubric_sha256": exp.digest(
            (ROOT / "docs" / "v2-evaluation.md").read_text("utf8")
        ),
        "dependencies_sha256": exp.digest(
            (ROOT / "requirements-lock.txt").read_text("utf8")
        ),
    }


def reserve(final):
    for parent in (OUTPUT.parent.parent, OUTPUT.parent, OUTPUT):
        if parent.is_symlink() or parent.is_junction():
            raise ValueError("Linked output directory.")
    path = OUTPUT / ("final" if final else f"practice-{uuid4().hex}")
    path.mkdir(parents=True, exist_ok=False)
    return path


def validate(cases, sources):
    """Check the entire practice-format key before sending any requests."""
    seen = set()
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty question list.")
    for c in cases:
        if not isinstance(c, dict) or not all(
            isinstance(c.get(k), str) and c[k].strip()
            for k in ("question", "id", "answer")
        ):
            raise ValueError("Invalid question fields.")
        if c["id"] in seen or not isinstance(c.get("evidence"), list):
            raise ValueError("Duplicate ID or missing evidence list.")
        seen.add(c["id"])
        AnswerRequest(query=c["question"], **SETTINGS)
        ids = set()
        for ref in c["evidence"]:
            if (
                not isinstance(ref, dict)
                or not isinstance(ref.get("id"), str)
                or not ref["id"]
            ):
                raise ValueError("Invalid evidence.")
            p = sources.get(ref["id"])
            if (
                not p
                or p.id in ids
                or ref.get("file") != p.filename
                or ref.get("heading") != p.heading
                or ref.get("quote", p.text) != p.text
            ):
                raise ValueError("Invalid evidence source.")
            ids.add(p.id)


def evaluate(cases, sources):
    rows = []
    with TestClient(
        app, base_url="http://localhost", raise_server_exceptions=False
    ) as client:
        for case in cases:
            response = client.post(
                "/answer", json={**SETTINGS, "query": case["question"]}
            )
            if response.status_code != 200:
                raise RuntimeError(
                    f"Request {len(rows) + 1} failed with HTTP {response.status_code}. No score."
                )
            data = response.json()
            if (
                data["warnings"]
                or data["model"] != SETTINGS["model"]
                or data["retrieval"] != SETTINGS["retrieval"]
            ):
                raise RuntimeError("Unexpected source warning or model.")
            required = [ref["id"] for ref in case["evidence"]]
            rows.append(
                {
                    "id": case["id"],
                    "required": required,
                    "ranked": [hit["id"] for hit in data["results"]],
                    "status": data["status"],
                    "timings_ms": data["timings_ms"],
                    "question": case["question"],
                    "expected": case["answer"],
                    "evidence": {pid: sources[pid].text for pid in required},
                    "retrieved": {
                        "response": data["answer"],
                        "displayed": data["claims"],
                    },
                }
            )
    positive = [r for r in rows if r["required"]]
    absent = [r for r in rows if not r["required"]]
    scores = {
        "count": len(rows),
        "retrieval": exp.retrieval_scores(rows),
        "false_refusals": exp.rate(
            sum(r["status"] == "refused" for r in positive), len(positive)
        ),
        "correct_refusals": exp.rate(
            sum(r["status"] == "refused" for r in absent), len(absent)
        ),
        "latency_ms": exp.latencies([r["timings_ms"] for r in rows]),
        "semantic_correctness": None,
    }
    return rows, scores


def grade_saved(name):
    """Score an existing sheet offline, without repeating any model calls."""
    if not re.fullmatch(r"practice-[0-9a-f]{32}|final", name):
        raise ValueError("Unknown release run.")
    path = exp.directory("release-runs", name)

    def read(file):
        target = path / file
        if target.is_symlink():
            raise ValueError("Linked report.")
        return json.loads(target.read_bytes())

    return rag_eval.grade(read("report.json"), read("review.json"), modes=MODES)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--practice", action="store_true")
    group.add_argument(
        "--grade", metavar="RUN", help="Score an existing review offline."
    )
    group.add_argument(
        "--final",
        action="store_true",
        help="Requires separate authorization and interactive confirmation.",
    )
    args = parser.parse_args(argv)
    if args.grade:
        print(json.dumps(grade_saved(args.grade), indent=2))
        return 0
    if args.final:
        if os.environ.get("CI") or not sys.stdin.isatty():
            parser.error("Interactive local authorization required.")
        if (
            input("Type AUTHORIZE ONE FINAL RUN to continue: ")
            != "AUTHORIZE ONE FINAL RUN"
        ):
            parser.error("Cancelled.")

    if (
        answers.local_host() != "127.0.0.1"
        or {p.name for p in note_files(DEMO)} != exp.DEMO_FILES
    ):
        raise ValueError("Expected native loopback and the five demo notes.")
    paragraphs = load_notes(DEMO)
    env = exp.environment()
    frozen = lock()
    if snapshot(env, paragraphs) != frozen:
        raise ValueError("Release freeze mismatch. Stop before reading questions.")
    path = reserve(args.final)
    key = PRACTICE.with_name("final.json") if args.final else PRACTICE
    if key.parent.is_symlink() or key.parent.is_junction() or key.is_symlink():
        raise ValueError("Linked question file.")
    cases = json.loads(key.read_bytes())
    sources = {p.id: p for p in paragraphs}
    validate(cases, sources)
    rows, scores = evaluate(cases, sources)
    if snapshot(exp.environment(), load_notes(DEMO)) != frozen:
        raise ValueError("Release freeze changed during the run.")
    split = "final" if args.final else "practice"
    report = {
        "split": split,
        "environment": env,
        "lock": frozen,
        "dataset_sha256": exp.dataset_hash(paragraphs, cases),
        "rows": rows,
    }
    exp.write(path / "report.json", report)
    exp.write(path / "review.json", rag_eval.review_rows(report, modes=MODES))
    exp.write(path / "scores.json", scores)
    print(
        f"{split}: {len(rows)} responses recorded in {path.name}. Semantic grading pending."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FileExistsError:
        sys.exit("Output already reserved. No repeat run permitted.")
    except (OSError, HTTPException, KeyError, ValueError, RuntimeError, EOFError):
        sys.exit(
            "Release check failed. No score issued. Inspect configuration before proceeding."
        )
