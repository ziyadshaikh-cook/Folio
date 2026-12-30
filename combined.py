"""Reciprocal rank fusion over Folio's two independent passage rankings."""

from dataclasses import dataclass

from bm25 import BM25Hit, BM25Index
from embeddings import EmbeddingHit, EmbeddingIndex
from profiling import timed
from retrieval import TOP_K, Paragraph

DEPTH = 20
RRF_K = 60


@dataclass(frozen=True)
class CombinedHit:
    paragraph: Paragraph
    bm25_rank: int | None
    embedding_rank: int | None

    @property
    def score(self) -> float:
        ranks = (self.bm25_rank, self.embedding_rank)
        return sum(1 / (RRF_K + rank) for rank in ranks if rank is not None)


@timed("fusion")
def fuse(
    sparse: list[BM25Hit], dense: list[EmbeddingHit], *, limit: int = TOP_K
) -> list[CombinedHit]:
    """Give an absent passage zero points from that list. Break ties by ID."""
    bm25 = {h.paragraph.id: i for i, h in enumerate(sparse, 1)}
    embeddings = {h.paragraph.id: i for i, h in enumerate(dense, 1)}
    passages = {h.paragraph.id: h.paragraph for h in [*sparse, *dense]}
    hits = [
        CombinedHit(p, bm25.get(pid), embeddings.get(pid))
        for pid, p in passages.items()
    ]
    return sorted(hits, key=lambda h: (-h.score, h.paragraph.id))[: max(0, limit)]


@dataclass
class CombinedIndex:
    """Borrow both indexes so switching methods never requires a second encoder."""

    bm25: BM25Index
    embeddings: EmbeddingIndex

    def search(
        self, query: str, *, filename: str | None = None, limit: int = TOP_K
    ) -> list[CombinedHit]:
        return fuse(
            self.bm25.search(query, filename=filename, limit=DEPTH),
            self.embeddings.search(query, filename=filename, limit=DEPTH),
            limit=limit,
        )
