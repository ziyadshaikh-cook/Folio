"""Session-local SQLite FTS5 ranking over Folio's existing passages."""

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass

from profiling import timed
from retrieval import TOP_K, Paragraph, words


@dataclass(frozen=True)
class BM25Hit:
    paragraph: Paragraph
    score: float


class BM25Index:
    @timed("bm25_build")
    def __init__(self, paragraphs: Iterable[Paragraph]):
        self.paragraphs = {p.id: p for p in paragraphs}
        # Streamlit may run a later request from this session on another thread.
        # Build once, then allow reads only. Never share across sessions.
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        try:
            self._db.execute("PRAGMA temp_store = MEMORY")
            self._db.execute("""
                CREATE VIRTUAL TABLE passages USING fts5(
                    pid UNINDEXED, filename UNINDEXED, heading, body,
                    tokenize = 'unicode61 remove_diacritics 0'
                )
            """)
            self._db.executemany(
                "INSERT INTO passages VALUES (?, ?, ?, ?)",
                (
                    (p.id, p.filename, p.heading, p.text)
                    for p in self.paragraphs.values()
                ),
            )
            self._db.commit()
            self._db.execute("PRAGMA query_only = ON")
        except sqlite3.Error:
            self.close()
            raise

    def close(self) -> None:
        self._db.close()

    @timed("bm25")
    def search(
        self, query: str, *, filename: str | None = None, limit: int = TOP_K
    ) -> list[BM25Hit]:
        # Only letter/number tokens enter MATCH. Quote even words like OR and NOT.
        expression = " OR ".join(f'"{term}"' for term in sorted(words(query)))
        if not expression or limit <= 0:
            return []
        rows = self._db.execute(
            """
            SELECT pid, bm25(passages) AS cost
            FROM passages
            WHERE passages MATCH ? AND (? IS NULL OR filename = ?)
            ORDER BY cost, pid
            LIMIT ?
            """,
            (expression, filename, filename, limit),
        )
        # SQLite ranks smaller values first. Show higher scores for better matches.
        return [BM25Hit(self.paragraphs[pid], -cost) for pid, cost in rows]
