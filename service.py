"""Document and retrieval lifecycle for local clients. Caller owns session state."""

import os
from contextlib import ExitStack, closing
from threading import Lock
from time import monotonic

import embeddings
import retrieval
import rewriting
from bm25 import BM25Index
from combined import CombinedIndex
from profiling import event, stage
from rerank import RerankedIndex

METHODS = ("keyword", "phrase", "bm25", "embeddings", "combined", "reranked")


class DemoBM25:
    """One opt-in read-only demo database. Hold the lock only for lexical search."""

    def __init__(self):
        self.lock = Lock()
        self.db = None
        self.expires = 0.0

    def search(self, index, query, filename):
        with self.lock:
            if (
                self.db is None
                or monotonic() >= self.expires
                or self.db.paragraphs != index.paragraphs
            ):
                event("demo_miss")
                db = BM25Index(index.paragraphs.values())
                if self.db is not None:
                    self.db.close()
                self.db = db
                self.expires = monotonic() + 300
            else:
                event("demo_hit")
            return rewriting.search(self.db, query, filename=filename)


DEMO_BM25 = DemoBM25()


class UnknownFile(ValueError):
    """No approved filename in this collection."""


def clear_private(state):
    for key in ("private_files", "private_embeddings", "private_index"):
        state.pop(key, None)
    db = state.pop("private_bm25", None)
    if db is not None:
        db.close()


def collection(demo, *, state=None, filename=None, method="keyword"):
    folder = retrieval.DEMO if demo else retrieval.PRIVATE
    if demo and state is not None:
        clear_private(state)
        return retrieval.Index(retrieval.load_notes(folder)), []
    with stage("discovery"):
        files = list(retrieval.note_files(folder))
    if filename is not None:
        if filename not in {f.name for f in files}:
            raise UnknownFile()
        # Preserve UI collection-wide FTS statistics. All ranking lists are
        # scoped before their cutoff, and context is bound to the hit's file.
        if method not in ("bm25", "combined", "reranked"):
            files = [f for f in files if f.name == filename]

    previous = state.get("private_files", {}) if state is not None else {}
    current = {}
    for f in files:
        stamp = None
        if state is not None:
            try:
                s = f.stat()
                stamp = (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
            except OSError:
                pass
        entry = previous.get(f.name)
        if stamp is None or entry is None or entry[0] != stamp or entry[1].retry:
            entry = (stamp, retrieval.read_for_search(f))
        current[f.name] = entry
    if state is not None and current == previous and "private_index" in state:
        return state["private_index"]
    index = retrieval.Index(p for _, read in current.values() for p in read.passages)
    warnings = [
        r.warning
        for name, (_, r) in current.items()
        if r.warning and (filename is None or name == filename)
    ]
    if state is not None:
        clear_private(state)
        state["private_files"] = current
        state["private_index"] = (index, warnings)
    return index, warnings


def dense_index(index, demo, state):
    key = "demo_embeddings" if demo else "private_embeddings"
    dense = state.get(key) if state is not None else None
    if (
        dense is None
        or dense.model_key != embeddings.model_key()
        or (
            demo
            and dense.paragraphs
            != sorted(index.paragraphs.values(), key=lambda p: p.id)
        )
    ):
        dense = embeddings.EmbeddingIndex(
            index.paragraphs.values(), cache_scope="demo" if demo else "private"
        )
        if state is not None and dense.paragraphs:
            state[key] = dense
    return dense


def search(
    index,
    demo,
    question,
    method,
    *,
    state=None,
    filename=None,
    mode="original",
    model="qwen2.5:0.5b",
    timeout=15,
):
    if method not in METHODS:
        raise ValueError("Unsupported search method.")
    if (
        demo
        and state is None
        and method == "bm25"
        and mode == "original"
        and os.getenv("FOLIO_REUSE_DEMO") == "1"
        and len(index.paragraphs) <= 500
        and sum(len(p.text) + len(p.heading) for p in index.paragraphs.values())
        <= 500000
    ):
        return DEMO_BM25.search(index, question, filename)
    with ExitStack() as stack:
        engine = index
        if method in {"bm25", "combined", "reranked"}:
            if demo or state is None:
                sparse = stack.enter_context(
                    closing(BM25Index(index.paragraphs.values()))
                )
            else:
                if "private_bm25" not in state:
                    state["private_bm25"] = BM25Index(index.paragraphs.values())
                sparse = state["private_bm25"]
            engine = sparse
        if method in {"embeddings", "combined", "reranked"}:
            dense = dense_index(index, demo, state)
            engine = dense if method == "embeddings" else CombinedIndex(sparse, dense)
            if method == "reranked":
                engine = RerankedIndex(engine)
        return rewriting.search(
            engine,
            question,
            mode,
            method=method,
            filename=filename,
            model=model,
            timeout=timeout,
        )
