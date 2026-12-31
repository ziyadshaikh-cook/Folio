"""Bounded fictional traffic to a fresh loopback-only Folio instance."""

import argparse
import ctypes
import json
import os
import socket
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from threading import Thread
from time import perf_counter, process_time, sleep
from unittest.mock import patch

import uvicorn

import api
import embeddings
import profiling
import retrieval
from experiments import (
    dataset_hash,
    development_data,
    digest,
    directory,
    distribution,
    environment,
    latencies,
    rate,
    write,
)

WORKLOADS = (
    "keyword",
    "bm25",
    "embeddings",
    "combined",
    "reranked",
    "rewrite",
    "answer",
    "bm25_answer",
    "invalid",
)
PRACTICE_HASH = "eaa80d7e34d2630625b4e19577325e10e1e853e3c8fec2961e37eeda97efadd7"


def memory():
    if sys.platform == "win32":
        # PROCESS_MEMORY_COUNTERS begins with two DWORDs then eight SIZE_Ts.
        class Counters(ctypes.Structure):
            _fields_ = [
                ("size", ctypes.c_uint32),
                ("faults", ctypes.c_uint32),
                ("values", ctypes.c_size_t * 8),
            ]

        counters = Counters()
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters)
        )
        return counters.values[0] / 2**20 if ok else None
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        2**20 if sys.platform == "darwin" else 1024
    )


def available():
    if sys.platform == "win32":
        fields = (ctypes.c_ulonglong * 8)(64)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(fields):
            return fields[2] / 2**20
    elif sys.platform.startswith("linux"):
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024
    return None


@contextmanager
def server():
    # The OS assigns a free port. Never attach to an existing server.
    with (
        socket.socket() as sock,
        tempfile.TemporaryDirectory() as tmp,
        patch.object(retrieval, "PRIVATE", Path(tmp)),
        patch.object(embeddings, "CACHE_DIR", Path(tmp) / "vectors"),
    ):
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(
            api.app,
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_config=None,
            ws="none",
        )
        instance = uvicorn.Server(config)
        worker = Thread(target=instance.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            until = perf_counter() + 12
            while not instance.started:
                if not worker.is_alive() or perf_counter() > until:
                    raise RuntimeError("Local test server failed to start.")
                sleep(0.01)
            yield port
        finally:
            instance.should_exit = True
            worker.join(timeout=100)


def send(port, workload, question, timeout):
    payload = {"collection": "harborlight", "query": question}
    endpoint = "/search"
    if workload in ("answer", "bm25_answer"):
        endpoint = "/answer"
        if workload == "bm25_answer":
            payload["retrieval"] = "bm25"
    elif workload == "rewrite":
        payload["rewrite"] = "both"
    elif workload == "invalid":
        payload["query"] = ""
    else:
        payload["retrieval"] = workload
    start = perf_counter()
    conn = HTTPConnection("127.0.0.1", port, timeout=timeout)
    data = {}
    try:
        conn.request(
            "POST", endpoint, json.dumps(payload), {"Content-Type": "application/json"}
        )
        response = conn.getresponse()
        status = str(response.status)
        data = json.loads(response.read())
    except TimeoutError:
        status = "timeout"
    except (OSError, HTTPException, ValueError):
        status = "error"
    finally:
        conn.close()
    return {
        "ms": (perf_counter() - start) * 1000,
        "status": status,
        "stages": data.get("timings_ms", {}),
        "rewrite": data.get("rewrite_status"),
        "answer": data.get("status"),
        "signature": digest(
            [
                data.get(k)
                for k in (
                    "results",
                    "claims",
                    "answer",
                    "rewrite_status",
                    "rewritten_query",
                )
            ]
        ),
    }


def summarize(rows, elapsed):
    statuses = Counter(r["status"] for r in rows)
    n = len(rows)
    return {
        "status": dict(statuses),
        "latency_ms": distribution(r["ms"] for r in rows),
        "stage_ms": latencies([r["stages"] for r in rows]),
        "requests_per_second": n / elapsed,
        "failures": rate(n - statuses["200"], n),
        "timeouts": rate(statuses["timeout"] + statuses["504"], n),
        "answers": dict(Counter(r["answer"] for r in rows if r.get("answer"))),
        "rewrites": dict(Counter(r["rewrite"] for r in rows if r.get("rewrite"))),
        "output_sha256": digest([r.get("signature") for r in rows]),
    }


def run(users, count, workloads, timeout=100):
    if (
        not users
        or sorted(set(users)) != users
        or users[0] != 1
        or max(users) > 10
        or not 1 <= count <= 300
        or count < max(users)
        or not 0.001 <= timeout <= 120
        or not workloads
        or len(workloads) != len(set(workloads))
        or not set(workloads) <= set(WORKLOADS)
    ):
        raise ValueError(
            "Use ascending distinct users starting at 1 up to 10, 1–300 requests and approved workloads."
        )
    ps, cases = development_data("practice")
    if dataset_hash(ps, cases) != PRACTICE_HASH:
        raise ValueError("Expected unchanged fictional practice data.")
    questions = [c["question"] for c in cases]
    report = {
        "environment": environment(),
        "reuse_demo": os.getenv("FOLIO_REUSE_DEMO") == "1",
        "dataset_sha256": PRACTICE_HASH,
        "requests_per_level": count,
        "timeout_s": timeout,
        "cold": {},
        "workloads": [],
        "completed": False,
    }
    start = perf_counter()
    with server() as port:
        report["startup_ms"] = (perf_counter() - start) * 1000
        for workload in workloads:
            free = available()
            if free is not None and free < 1024:
                report["stop"] = "Low available memory."
                return report
            cold = send(port, workload, questions[0], timeout)
            report["cold"][workload] = cold
            expected = "422" if workload == "invalid" else "200"
            if cold["status"] != expected:
                report["stop"] = "First request failed."
                return report
            for concurrency in users:
                free = available()
                if free is not None and free < 1024:
                    report["stop"] = "Low available memory."
                    return report
                before = profiling.COUNTS.copy()
                cpu = process_time()
                start = perf_counter()
                with ThreadPoolExecutor(max_workers=concurrency) as pool:
                    rows = list(
                        pool.map(
                            lambda i, workload=workload: send(
                                port, workload, questions[i % len(questions)], timeout
                            ),
                            range(count),
                        )
                    )
                elapsed = perf_counter() - start
                usage = (process_time() - cpu) / elapsed
                report["workloads"].append(
                    {
                        "workload": workload,
                        "users": concurrency,
                        **summarize(rows, elapsed),
                        "cpu_percent_of_host": 100 * usage / (os.cpu_count() or 1),
                        "peak_process_mib": memory(),
                        "available_before_mib": free,
                        "counters": dict(profiling.COUNTS - before),
                    }
                )
                if any(r["status"] != expected for r in rows):
                    report["stop"] = "Stopped before increasing load after an error."
                    return report
    report["completed"] = True
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--users", type=int, nargs="+", default=[1])
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument(
        "--workloads", choices=WORKLOADS, nargs="+", default=["keyword", "bm25"]
    )
    parser.add_argument("--timeout", type=float, default=100)
    args = parser.parse_args()
    path = directory("performance", args.run)
    if path.exists():
        parser.error("Choose a new run name.")
    result = run(args.users, args.requests, args.workloads, args.timeout)
    write(path / "report.json", result)
    for w in result["workloads"]:
        print(
            w["workload"],
            w["users"],
            w["status"],
            round(w["requests_per_second"], 2),
            w["latency_ms"],
        )
    if not result["completed"]:
        raise SystemExit(result["stop"])
