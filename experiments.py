"""Shared reporting for the two fixed, fictional development collections."""

import hashlib
import json
import math
import os
import platform
import re
import shutil
import sqlite3
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from statistics import median

import embeddings
import rerank
from combined import DEPTH, RRF_K
from compare import SPLITS, load_split
from retrieval import ROOT, note_files

DEMO_FILES = {"archive.md", "field.md", "programming.md", "studio.txt", "volunteers.md"}
REPORTS = ROOT / "benchmarks" / "v2"


def development_data(split):
    folder, key = SPLITS[split]
    if key.is_symlink() or folder.is_symlink() or folder.is_junction():
        raise ValueError("Linked dataset.")
    if split == "practice" and {p.name for p in note_files(folder)} != DEMO_FILES:
        raise ValueError("Expected only the five fictional notes.")
    return load_split(split)


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def environment():
    git = shutil.which("git")
    commit = None
    if git:
        # Fixed executable and arguments. No dataset or CLI input enters this call.
        rev = subprocess.run(  # noqa: S603, RUF100
            [git, "rev-parse", "HEAD"],
            check=False,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if rev.returncode == 0:
            commit = rev.stdout.strip()
    packages = {}
    for key in ("torch", "transformers", "numpy", "fastapi", "uvicorn", "tokenizers"):
        try:
            packages[key] = version(key)
        except PackageNotFoundError:
            packages[key] = None
    files = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in ROOT.glob("*.py")
        if not p.is_symlink()
    }
    return {
        "utc": datetime.now(UTC).isoformat(),
        "commit": commit,
        "source_sha256": digest(files),
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "packages": packages,
        "encoder": embeddings.REVISION,
        "reranker": rerank.REVISION,
        "shortlist": rerank.SHORTLIST,
        "rrf_k": RRF_K,
        "depth": DEPTH,
        "k": 3,
    }


def dataset_hash(paragraphs, cases):
    return digest([[asdict(p) for p in paragraphs], cases])


def directory(group, run):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", run):
        raise ValueError("Use a simple run name.")
    path = REPORTS / group / run
    for parent in (REPORTS.parent, REPORTS, path.parent, path):
        if parent.is_symlink() or parent.is_junction():
            raise ValueError("Linked report path.")
    return path


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def rate(num, den):
    return {
        "numerator": num,
        "denominator": den,
        "percent": round(num * 100 / den, 2) if den else None,
    }


def distribution(values):
    xs = sorted(values)
    n = len(xs)
    if not n:
        return None
    return {
        "samples": n,
        "median": median(xs),
        "p95": xs[math.ceil(0.95 * n) - 1],
        "p99": xs[math.ceil(0.99 * n) - 1] if n >= 100 else None,
        "max": xs[-1],
    }


def latencies(timings):
    return {
        k: distribution(t[k] for t in timings if k in t)
        for k in sorted({k for t in timings for k in t})
    }


def retrieval_scores(rows):
    answerable = [r for r in rows if r["required"]]
    missing = [r for r in rows if not r["required"]]
    hits = complete = required = 0
    rr = ndcg = 0.0
    for r in answerable:
        ids = set(r["required"])
        ranks = [i for i, pid in enumerate(r["ranked"][:3], 1) if pid in ids]
        hits += len(ranks)
        complete += len(ranks) == len(ids)
        required += len(ids)
        rr += 1 / ranks[0] if ranks else 0
        ideal = sum(1 / math.log2(i + 2) for i in range(min(3, len(ids))))
        ndcg += sum(1 / math.log2(i + 1) for i in ranks) / ideal
    n = len(answerable)
    return {
        "complete_at_3": rate(complete, n),
        "micro_recall_at_3": rate(hits, required),
        "precision_at_3": rate(hits, 3 * n),
        "mrr_at_3": rr / n if n else None,
        "binary_ndcg_at_3": ndcg / n if n else None,
        "results_on_absent": rate(
            sum(bool(r["ranked"]) for r in missing), len(missing)
        ),
    }
