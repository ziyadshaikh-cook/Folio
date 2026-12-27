"""Exercise fusion with controlled ranks and with both real index classes."""

from contextlib import closing

import pytest

from bm25 import BM25Hit, BM25Index
from embeddings import EmbeddingHit, EmbeddingIndex
from retrieval import Paragraph


def test_fusion_uses_ranks_not_raw_scores_and_breaks_ties_by_id():
    from combined import fuse

    a, b, c, d = [Paragraph("doc.pdf", n, "", "example", n) for n in range(1, 5)]
    sparse = [BM25Hit(b, 990), BM25Hit(a, 20), BM25Hit(c, 1)]
    dense = [EmbeddingHit(a, 0.8), EmbeddingHit(b, 0.7), EmbeddingHit(d, 0.6)]
    hits = fuse(sparse, dense)
    assert [h.paragraph for h in hits] == [a, b, c]
    assert hits[0].score == hits[1].score == pytest.approx(1 / 61 + 1 / 62)
    assert (hits[0].bm25_rank, hits[0].embedding_rank) == (2, 1)
    assert hits[2].score == pytest.approx(1 / 63)
    assert hits[2].embedding_rank is None
    assert fuse([], dense)[0].bm25_rank is None
    assert fuse([], []) == []


def test_shortlists_go_beyond_three_and_apply_file_scope_first(tied_embeddings):
    from combined import CombinedIndex

    docs = [Paragraph("a.md", n, "", "filler") for n in range(1, 20)]
    twentieth = Paragraph("b.pdf", 1, "", "target", 7)
    last = Paragraph("b.pdf", 2, "", "other", 8)
    docs.extend([twentieth, last])
    dense = EmbeddingIndex(docs)
    with closing(BM25Index(docs)) as sparse:
        index = CombinedIndex(sparse, dense)
        assert len(dense.search("target")) == 3
        assert len(sparse.search("filler")) == 3
        hit = index.search("target")[0]
        assert hit.paragraph == twentieth
        assert (hit.bm25_rank, hit.embedding_rank) == (1, 20)
        # Rank 21 is outside the dense shortlist. Each list's #1 gets one
        # vote, so a.md wins the tie by ID.
        assert index.search("other")[0].paragraph == docs[0]
        scoped = index.search("other", filename="b.pdf")
        assert [h.paragraph for h in scoped] == [last, twentieth]
        assert scoped[0].embedding_rank == 2
        assert index.search("other", filename="missing") == []
        assert index.search("?!") == []
        assert index.search("target") == index.search("target")


def test_bm25_can_also_promote_a_deeper_candidate(tied_embeddings):
    from combined import CombinedIndex

    docs = [Paragraph("book.md", n, "", "course") for n in range(1, 26)]
    dense = EmbeddingIndex(docs)
    assert len(dense.search("course", limit=20)) == 20
    with closing(BM25Index(docs)) as sparse:
        assert len(sparse.search("course", limit=20)) == 20
        assert not dense.search("course", limit=0)
        assert not sparse.search("course", limit=0)
        hits = CombinedIndex(sparse, dense).search("course")
        assert [h.paragraph.number for h in hits] == [1, 2, 3]
        dense.vectors[:19] = 0
        best = CombinedIndex(sparse, dense).search("course")[0]
        assert (best.bm25_rank, best.embedding_rank) == (20, 1)
