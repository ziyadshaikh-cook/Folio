"""Local read-only Folio API. No remote model URLs or arbitrary file paths."""

import json
import sqlite3
from contextlib import closing
from http.client import HTTPConnection
from http.client import HTTPException as ProtocolError
from importlib.util import find_spec
from threading import BoundedSemaphore
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.exceptions import HTTPException as StarletteError
from starlette.middleware.trustedhost import TrustedHostMiddleware

import answers
import embeddings
import pipeline
import profiling
import rerank
import retrieval
import service
from refusal import REFUSAL

VERSION = "2.0.0-rc.1"
app = FastAPI(title="Folio", version=VERSION, docs_url=None, redoc_url=None)
Model = Literal["qwen2.5:0.5b", "llama3.2"]
Method = Literal["keyword", "phrase", "bm25", "embeddings", "combined", "reranked"]
slots = BoundedSemaphore(10)
inference = BoundedSemaphore(1)
MAX_BYTES = 16384


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    collection: Literal["harborlight", "private"]
    query: str = Field(min_length=1, max_length=500)
    filename: str | None = Field(default=None, min_length=1, max_length=255)
    retrieval: Method = "keyword"
    rewrite: Literal["original", "rewrite", "both"] = "original"
    rewrite_model: Model = answers.MODEL
    rewrite_timeout: int = Field(default=15, ge=1, le=60)

    @field_validator("query")
    @classmethod
    @profiling.timed("query_preprocessing")
    def require_words(cls, value: str) -> str:
        if not retrieval.words(value) or not all(
            c.isprintable() or c.isspace() for c in value
        ):
            raise ValueError("Enter at least one word or number.")
        return value


class AnswerRequest(SearchRequest):
    model: Model = answers.MODEL
    repair: bool = False
    nearby: bool = False


class Source(BaseModel):
    id: str
    filename: str
    number: int
    page: int | None


class Result(Source):
    heading: str
    text: str
    score: int | float
    ranks: dict[str, int | None] = Field(default_factory=dict)


class Citation(Source):
    answer: str
    quote: str
    end_number: int


class SearchResponse(BaseModel):
    results: list[Result]
    warnings: list[str]
    retrieval: Method
    rewrite_status: str
    rewritten_query: str | None
    timings_ms: dict[str, float]


class AnswerResponse(SearchResponse):
    status: Literal["verified", "refused"]
    answer: str
    claims: list[Citation]
    model: Model


class Health(BaseModel):
    status: str
    version: str
    methods: list[str]
    ready: dict[str, bool]
    models: dict[str, bool]


class Error(BaseModel):
    code: str
    detail: str


def problem(status, code, detail):
    return JSONResponse(
        status_code=status, content=Error(code=code, detail=detail).model_dump()
    )


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return problem(
        422, "invalid_request", "Check the collection, query and supported options."
    )


@app.exception_handler(StarletteError)
async def failure(request, exc):
    code = {404: "not_found", 503: "unavailable", 504: "timeout", 429: "busy"}.get(
        exc.status_code, "request_error"
    )
    return problem(exc.status_code, code, exc.detail)


class BodyLimit:
    """Count streamed chunks even when Content-Length is absent."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_BYTES:
                return await problem(413, "too_large", "Request exceeds 16 KiB.")(
                    scope, receive, send
                )
            if not message.get("more_body"):
                break
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        async def no_store(event):
            if event["type"] == "http.response.start":
                event["headers"].append((b"cache-control", b"no-store"))
            await send(event)

        return await self.app(scope, replay, no_store)


app.add_middleware(BodyLimit)
app.add_middleware(profiling.Monitor)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return PlainTextResponse(profiling.render(), media_type="text/plain; version=0.0.4")


def installed_models():
    with closing(HTTPConnection(answers.local_host(), 11434, timeout=2)) as conn:
        try:
            conn.request("GET", "/api/tags")
            reply = conn.getresponse()
            if reply.status == 200:
                return {
                    item["name"]
                    for item in json.loads(reply.read(262144))["models"]
                    if isinstance(item["name"], str)
                }
        except (OSError, ProtocolError, KeyError, TypeError, ValueError):
            pass
    return None


@app.get("/health")
def health() -> Health:
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE check_fts USING fts5(body)")
        bm25 = True
    except sqlite3.Error:
        bm25 = False
    deps = all(
        find_spec(name) is not None
        for name in ("torch", "transformers", "tokenizers", "numpy")
    )

    def assets(folder):
        return deps and all(
            (folder / name).is_file()
            for name in ("config.json", "tokenizer.json", "model.safetensors")
        )

    dense = assets(embeddings.MODEL_DIR)
    installed = installed_models()
    tags = installed or set()
    return Health(
        status="ok",
        version=VERSION,
        methods=list(service.METHODS),
        ready={
            "keyword": True,
            "phrase": True,
            "bm25": bm25,
            "embeddings": dense,
            "combined": bm25 and dense,
            "reranked": bm25 and dense and assets(rerank.MODEL_DIR),
            "ollama": installed is not None,
        },
        models={
            answers.MODEL: answers.MODEL in tags,
            "llama3.2": bool({"llama3.2", "llama3.2:latest"} & tags),
        },
    )


def source(p):
    return {"id": p.id, "filename": p.filename, "number": p.number, "page": p.page}


def execute(request):
    start = perf_counter()
    demo = request.collection == "harborlight"
    index, warnings = service.collection(
        demo, filename=request.filename, method=request.retrieval
    )
    loaded = perf_counter()
    q = request.query
    result = service.search(
        index,
        demo,
        q,
        request.retrieval,
        filename=request.filename,
        mode=request.rewrite,
        model=request.rewrite_model,
        timeout=request.rewrite_timeout,
    )
    times = {
        "load": (loaded - start) * 1000,
        "retrieval": result.retrieval_ms,
        "rewrite": result.change.ms,
    }
    rows = [
        Result(
            **source(h.paragraph),
            heading=h.paragraph.heading,
            text=h.paragraph.text,
            score=h.score,
            ranks={k: v for k, v in vars(h).items() if k.endswith("_rank")},
        )
        for h in result.hits
    ]
    data = {
        "results": rows,
        "warnings": warnings,
        "retrieval": request.retrieval,
        "rewrite_status": result.change.status,
        "rewritten_query": result.change.query
        if result.change.status == "applied"
        else None,
    }
    if isinstance(request, AnswerRequest):
        result_answer = pipeline.answer(
            q,
            [h.paragraph for h in result.hits],
            index.paragraphs,
            model=request.model,
            repair=request.repair,
            nearby=request.nearby,
        )
        profile = profiling.CURRENT.get()
        if profile and profile.enabled:
            profile.ms.update(result_answer.timings)
        if result_answer.error:
            if result_answer.error == "timeout":
                profiling.event("answer_timeout")
                raise HTTPException(504, "Local answer model timed out.")
            raise HTTPException(
                503, "Check local Ollama, model installation and response format."
            )
        times.update(result_answer.timings)
        if not result_answer.displayed:
            profiling.event("refusal")
        claims = [
            Citation(
                **source(c.paragraph),
                end_number=getattr(c.paragraph, "end_number", c.paragraph.number),
                answer=c.answer,
                quote=c.quote,
            )
            for c in result_answer.displayed
        ]
        data.update(
            model=request.model,
            claims=claims,
            status="verified" if claims else "refused",
            answer="\n".join(c.answer for c in claims) or REFUSAL,
        )
    profile = profiling.CURRENT.get()
    if profile and profile.enabled:
        times.update(profile.ms)
    return {**data, "timings_ms": times}


def handle(request):
    start = perf_counter()
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "Busy. Try again shortly.")
    heavy = (
        isinstance(request, AnswerRequest)
        or request.rewrite != "original"
        or request.retrieval in ("embeddings", "combined", "reranked")
    )
    acquired = False
    try:
        if heavy:
            with profiling.stage("queue"):
                acquired = inference.acquire(timeout=5)
            if not acquired:
                raise HTTPException(429, "Local model busy.")
        response = execute(request)
        response["timings_ms"]["total"] = (perf_counter() - start) * 1000
        return response
    except service.UnknownFile as exc:
        raise HTTPException(404, "File not found in this collection.") from exc
    except sqlite3.Error as exc:
        raise HTTPException(503, "BM25 unavailable. Check SQLite FTS5.") from exc
    except rerank.RerankError as exc:
        raise HTTPException(503, "Check the local cross-encoder setup.") from exc
    except embeddings.EmbeddingError as exc:
        raise HTTPException(503, "Check the local MiniLM setup.") from exc
    except (ValueError, OSError, RuntimeError, MemoryError) as exc:
        raise HTTPException(503, "Collection or local search unavailable.") from exc
    finally:
        if acquired:
            inference.release()
        slots.release()


ERRORS = {s: {"model": Error} for s in (404, 413, 422, 429, 503, 504)}


@app.post("/search", response_model=SearchResponse, responses=ERRORS)
def search(request: SearchRequest):
    return handle(request)


@app.post("/answer", response_model=AnswerResponse, responses=ERRORS)
def answer(request: AnswerRequest):
    return handle(request)
