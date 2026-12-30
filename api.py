"""Loopback-only notebook entry point for Folio keyword retrieval."""

from dataclasses import asdict
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

import retrieval

app = FastAPI(title="Folio", docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collection: Literal["harborlight", "private"]
    query: str = Field(min_length=1, max_length=500)
    filename: str | None = Field(default=None, min_length=1)

    @field_validator("query")
    @classmethod
    def require_words(cls, value: str) -> str:
        if not retrieval.words(value):
            raise ValueError("Enter at least one word or number.")
        return value


@app.post("/search")
def search(request: SearchRequest):
    folder = (
        retrieval.DEMO if request.collection == "harborlight" else retrieval.PRIVATE
    )
    try:
        files = list(retrieval.note_files(folder))
    except (ValueError, OSError) as exc:
        raise HTTPException(503, "Collection unavailable.") from exc
    if request.filename is not None:
        files = [p for p in files if p.name == request.filename]
        if not files:
            raise HTTPException(404, "File not found in this collection.")

    reads = [retrieval.read_for_search(p) for p in files]
    index = retrieval.Index(p for read in reads for p in read.passages)
    return {
        "results": [
            {"id": hit.paragraph.id, **asdict(hit.paragraph), "score": hit.score}
            for hit in index.search(request.query)
        ],
        "warnings": [read.warning for read in reads if read.warning],
    }
