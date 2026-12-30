"""Request-scoped monotonic timings and bounded, content-free counters."""

import json
import logging
import os
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from threading import Lock
from time import perf_counter

BUCKETS = (0.0001, 0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 90)
EVENTS = {
    "cache_hit",
    "cache_miss",
    "encoder_load",
    "reranker_load",
    "refusal",
    "rewrite_timeout",
    "answer_timeout",
    "rewrite_unavailable",
    "rewrite_invalid",
    "demo_hit",
    "demo_miss",
}
LOCK = Lock()
COUNTS = Counter()
SUMS = Counter()
BUCKET_COUNTS = Counter()


@dataclass
class Profile:
    enabled: bool
    ms: Counter = field(default_factory=Counter)
    events: Counter = field(default_factory=Counter)


CURRENT: ContextVar[Profile | None] = ContextVar("folio_profile", default=None)


def event(name):
    p = CURRENT.get()
    if p and name in EVENTS:
        p.events[name] += 1


@contextmanager
def stage(name):
    p = CURRENT.get()
    if p is None or not p.enabled:
        yield
        return
    start = perf_counter()
    try:
        yield
    finally:
        p.ms[name] += (perf_counter() - start) * 1000


def timed(name):
    def decorate(fn):
        @wraps(fn)
        def run(*args, **kwargs):
            if CURRENT.get() is None:
                return fn(*args, **kwargs)
            with stage(name):
                return fn(*args, **kwargs)

        return run

    return decorate


def observe(route, status, p):
    with LOCK:
        COUNTS[f'folio_requests_total{{operation="{route}",status="{status}"}}'] += 1
        for key, n in p.events.items():
            if key.startswith(("demo_", "cache_")):
                store, result = key.split("_")
                cache = "vectors" if store == "cache" else "demo"
                label = f'folio_cache_total{{cache="{cache}",result="{result}"}}'
            elif key.endswith("_timeout"):
                label = f'folio_timeouts_total{{stage="{key.split("_")[0]}"}}'
            elif key.endswith("_load"):
                label = f'folio_model_loads_total{{model="{key.split("_")[0]}"}}'
            elif key == "refusal":
                label = "folio_refusals_total"
            else:
                label = f'folio_rewrite_fallback_total{{reason="{key}"}}'
            COUNTS[label] += n
        for name, ms in p.ms.items():
            SUMS[name] += ms / 1000
            for bound in BUCKETS:
                if ms <= bound * 1000:
                    BUCKET_COUNTS[name, bound] += 1
            BUCKET_COUNTS[name, "+Inf"] += 1
    if os.getenv("FOLIO_LOG") == "1":
        logging.getLogger("folio").warning(
            json.dumps(
                {
                    "operation": route,
                    "status": status,
                    "duration_ms": round(p.ms["request"], 3),
                    "events": dict(p.events),
                }
            )
        )


def render():
    with LOCK:
        lines = [f"{label} {n}" for label, n in sorted(COUNTS.items())]
        lines.append("# TYPE folio_stage_seconds histogram")
        for name, total in sorted(SUMS.items()):
            for bound in (*BUCKETS, "+Inf"):
                lines.append(
                    f'folio_stage_seconds_bucket{{stage="{name}",le="{bound}"}} {BUCKET_COUNTS[name, bound]}'
                )
            lines.append(
                f'folio_stage_seconds_count{{stage="{name}"}} {BUCKET_COUNTS[name, "+Inf"]}'
            )
            lines.append(f'folio_stage_seconds_sum{{stage="{name}"}} {total}')
        return "\n".join(lines) + "\n"


class Monitor:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["path"] not in ("/search", "/answer")
            or scope["method"] != "POST"
        ):
            return await self.app(scope, receive, send)
        profile = Profile(os.getenv("FOLIO_PROFILE") != "0")
        token = CURRENT.set(profile)
        start = perf_counter()
        status = 500

        async def record(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, record)
        finally:
            CURRENT.reset(token)
            profile.ms["request"] = (perf_counter() - start) * 1000
            observe(scope["path"][1:], status, profile)
