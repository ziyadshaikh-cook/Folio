"""Diagnose BM25 reuse differences on fictional inputs, with real local Qwen."""

import argparse
import os
from unittest.mock import patch

from fastapi.testclient import TestClient

import answers
from api import app
from experiments import (
    dataset_hash,
    development_data,
    digest,
    directory,
    environment,
    write,
)
from load_test import PRACTICE_HASH


def compare():
    docs, cases = development_data("practice")
    if dataset_hash(docs, cases) != PRACTICE_HASH:
        raise ValueError("Use the unchanged fictional collection.")
    chat = answers.chat
    rows = []
    with TestClient(app, base_url="http://localhost") as client:
        for case in cases:
            runs = []

            def observe(payload, runs=runs):
                draft = chat(payload)
                runs[-1].update(prompt=digest(payload), draft=digest(draft))
                return draft

            for flag in ("0", "1", "1", "0"):
                runs.append({"reuse": flag == "1"})
                with (
                    patch.dict(os.environ, FOLIO_REUSE_DEMO=flag),
                    patch.object(answers, "chat", observe),
                ):
                    response = client.post(
                        "/answer",
                        json={
                            "query": case["question"],
                            "collection": "harborlight",
                            "retrieval": "bm25",
                        },
                    )
                response.raise_for_status()
                data = response.json()
                runs[-1].update(
                    results=digest(data["results"]),
                    claims=digest(data["claims"]),
                    answer=digest(data["answer"]),
                    status=data["status"],
                )
            varied = [
                key
                for key in ("results", "prompt", "draft", "claims", "answer", "status")
                if len({r.get(key) for r in runs}) > 1
            ]
            same_setting = [
                key
                for key in varied
                if runs[0].get(key) != runs[3].get(key)
                or runs[1].get(key) != runs[2].get(key)
            ]
            rows.append(
                {
                    "id": case["id"],
                    "varied": varied,
                    "within_setting": same_setting,
                    "runs": runs,
                }
            )
    return {
        "environment": environment(),
        "dataset_sha256": PRACTICE_HASH,
        "model": answers.MODEL,
        "options": answers.generation_options(),
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    path = directory("performance", parser.parse_args().run)
    if path.exists():
        parser.error("Choose an unused name.")
    results = compare()
    write(path / "report.json", results)
    print(
        [
            (r["id"], r["varied"], r["within_setting"])
            for r in results["rows"]
            if r["varied"]
        ]
    )
