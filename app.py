"""Folio — single-page local search."""

import sqlite3
from base64 import b64encode
from contextlib import closing, nullcontext
from html import escape

import streamlit as st

import rewriting
from answers import AnswerError, draft
from bm25 import BM25Hit, BM25Index
from combined import DEPTH, CombinedHit, CombinedIndex
from embeddings import MAX_TOKENS, EmbeddingHit, EmbeddingIndex, model_key
from refusal import REFUSAL, verify
from rerank import RerankedHit, RerankedIndex, RerankError
from retrieval import (
    DEMO,
    PRIVATE,
    ROOT,
    TOKEN,
    Hit,
    Index,
    Paragraph,
    load_notes,
    note_files,
    read_for_search,
    words,
)

EXAMPLE = (
    "When does the archive backup run and where should I return borrowed microphones?"
)
METHODS = {
    "Keywords": ("keyword", "One point per distinct matching word."),
    "BM25": ("bm25", "Rare words carry more weight. Higher scores rank first."),
    "Embeddings": (
        "embeddings",
        "Similar wording or meaning can match. Check the source.",
    ),
    "Combined": ("combined", "Combines BM25 and Embeddings by rank."),
    "Reranked": (
        "reranked",
        "Reads the question with each of the top 20 Combined passages.",
    ),
    "Literal phrase": ("phrase", "The full phrase must appear exactly, ignoring case."),
}


def icon(name: str) -> str:
    """Embed only bundled artwork, since Streamlit strips inline SVG."""
    data = (ROOT / "assets" / f"{name}.svg").read_bytes()
    source = b64encode(data).decode("ascii")
    return f'<img class="icon-{name}" alt="" src="data:image/svg+xml;base64,{source}">'


def highlight(text: str, terms: set[str]) -> str:
    """Only insert our own markup. Never interpret Markdown or HTML in a note."""
    fragments = []
    start = 0
    for token in TOKEN.finditer(text):
        if token[0].lower() in terms:
            fragments.append(escape(text[start : token.start()]))
            fragments.append(f"<mark>{escape(token[0])}</mark>")
            start = token.end()
    return "".join(fragments) + escape(text[start:])


def rank_label(rank: int | None) -> str:
    return f"#{rank}" if rank is not None else f"outside top {DEPTH}"


def result_card(
    hit: Hit | BM25Hit | EmbeddingHit | CombinedHit | RerankedHit, terms: set[str]
) -> str:
    p = hit.paragraph
    ranks = ""
    if isinstance(hit, rewriting.QueryHit):
        score = f"Query RRF {hit.score:.5f}"
        ranks = f'<div class="hint">Original {rank_label(hit.original_rank)} · Rewrite {rank_label(hit.rewritten_rank)}</div>'
    elif isinstance(hit, BM25Hit):
        score = f"BM25 score {hit.score:.5g}"
    elif isinstance(hit, EmbeddingHit):
        score = f"Cosine {hit.score:.3f}"
    elif isinstance(hit, RerankedHit):
        score = f"Rerank {hit.score:.5g}"
        ranks = f'<div class="hint">Combined #{hit.combined_rank}</div>'
    elif isinstance(hit, CombinedHit):
        score = f"RRF {hit.score:.5f}"
        ranks = (
            f'<div class="hint">BM25 {rank_label(hit.bm25_rank)} · '
            f"Embeddings {rank_label(hit.embedding_rank)}</div>"
        )
    else:
        score = f"Score {hit.score}"
    title = highlight(p.heading, terms) or ("PDF passage" if p.page else "No heading")
    page = f'<span class="page">Page {p.page}</span>' if p.page else ""
    return f"""
    <article class="passage">
      <div class="meta">
        {icon("file")}
        <span class="file">{escape(p.filename)}</span>
        {page}
        <span class="number">· &nbsp; ¶ {p.number:03d}</span>
        <span class="score">{score}</span>
      </div>
      {ranks}
      <h3>{title}</h3>
      <p>{highlight(p.text, terms)}</p>
    </article>"""


def show_context(index: Index, passage: Paragraph, rank: int) -> None:
    """Look up adjacent paragraph numbers only after the results are ranked."""
    neighbors = []
    for offset, label in ((-1, "Previous paragraph"), (1, "Next paragraph")):
        pid = f"{passage.filename}:{passage.number + offset:03d}"
        neighbor = index.paragraphs.get(pid)
        if neighbor is not None and neighbor.page == passage.page:
            neighbors.append((label, neighbor))
    if not neighbors:
        return
    title = "Surrounding paragraphs" if len(neighbors) == 2 else neighbors[0][0]
    with st.expander(f"{title} · Result {rank}", type="compact"):
        for label, neighbor in neighbors:
            st.caption(f"{label} · ¶ {neighbor.number:03d}")
            st.text(neighbor.text)


def search_controls(demo: bool) -> tuple[str, str]:
    key = "demo" if demo else "private"
    with (
        st.form("search", border=False),
        st.container(
            horizontal=True, wrap=False, key="query", vertical_alignment="center"
        ),
    ):
        query = st.text_input(
            "Search your notes",
            EXAMPLE if demo else "",
            type="search",
            placeholder="Ask a question or enter a phrase…",
            label_visibility="collapsed",
            key=f"question_{key}",
            max_chars=500,
        )
        st.form_submit_button("Search", type="primary", key="submit_search")

    with st.container(horizontal=True, key="options", vertical_alignment="center"):
        mode = st.segmented_control(
            "Search method",
            list(METHODS),
            default="Keywords",
            required=True,
            label_visibility="collapsed",
        )
        method, hint = METHODS[mode]
        st.html(f'<div class="hint">{hint}</div>', width="content")
    return query.strip(), method


def clear_private_indexes() -> None:
    st.session_state.pop("private_files", None)
    st.session_state.pop("private_embeddings", None)
    st.session_state.pop("private_index", None)
    cached = st.session_state.pop("private_bm25", None)
    if cached is not None:
        cached.close()


def bm25_index(index: Index, demo: bool):
    if demo:
        return closing(BM25Index(index.paragraphs.values()))
    if "private_bm25" not in st.session_state:
        st.session_state.private_bm25 = BM25Index(index.paragraphs.values())
    return nullcontext(st.session_state.private_bm25)


def embedding_index(index: Index, demo: bool) -> EmbeddingIndex:
    key = "demo_embeddings" if demo else "private_embeddings"
    cached = st.session_state.get(key)
    if (
        cached is None
        or cached.model_key != model_key()
        or (
            demo
            and cached.paragraphs
            != sorted(index.paragraphs.values(), key=lambda p: p.id)
        )
    ):
        with st.spinner("Loading saved embeddings and encoding new or changed files…"):
            cached = EmbeddingIndex(
                index.paragraphs.values(), cache_scope="demo" if demo else "private"
            )
        st.session_state[key] = cached
    if cached.cache_error:
        st.caption("Some embeddings could not be saved locally. Search still works.")
    if cached.truncated:
        st.caption(
            f"Passages longer than {MAX_TOKENS} tokens: {cached.truncated}. "
            "MiniLM searched the beginning of each. Results show the full text."
        )
    return cached


def collection_index(demo: bool) -> tuple[Index, list[str]]:
    """Keep private documents only in this session, until files or collection change."""
    if demo:
        clear_private_indexes()
        return Index(load_notes(DEMO)), []

    previous = st.session_state.get("private_files", {})
    current = {}
    for file in note_files(PRIVATE):
        try:
            stat = file.stat()
            stamp = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
        except OSError:
            stamp = None
        entry = previous.get(file.name)
        if stamp is None or entry is None or entry[0] != stamp or entry[1].retry:
            with st.spinner("Reading your notes on this computer…"):
                entry = (stamp, read_for_search(file))
        current[file.name] = entry
    cached = st.session_state.get("private_index")
    if cached is None or current != previous:
        clear_private_indexes()
        reads = [result for _, result in current.values()]
        cached = (
            Index(p for result in reads for p in result.passages),
            [result.warning for result in reads if result.warning],
        )
        st.session_state.private_files = current
        st.session_state.private_index = cached
    return cached


def show_answer(query: str, passages: list[Paragraph], index=None) -> None:
    repair = st.checkbox(
        "Try correcting sentence citations",
        help="If the cited sentence lacks the answer, look for one exact match "
        "in the same paragraph. Check the quote before relying on it.",
    )
    expanded = index is not None and st.checkbox("Include nearby sentences")
    model = st.radio("Answer model", ["qwen2.5:0.5b", "llama3.2"], horizontal=True)
    if not st.button("Draft answer locally", key="local_answer"):
        return
    from answer_context import window_sources

    refs = window_sources(query, passages, index) if expanded else None
    try:
        with st.spinner("Reading these passages locally…"):
            claims = verify(
                query,
                passages,
                draft(
                    query,
                    passages,
                    repair=repair,
                    refs=refs,
                    model=model,
                    auto_device=bool(expanded or model == "llama3.2"),
                ),
                refs=refs,
            )
    except AnswerError:
        st.warning(
            f"Check that Ollama is running with {model} installed. Your search results are still available."
        )
        return
    if not claims:
        st.info(REFUSAL)
        st.caption(
            "Folio could not verify an answer in these results. Check the passages below."
        )
        return
    st.subheader("Draft answer")
    st.caption(
        "Check the original passage. A quote can be incomplete or contain "
        "instructions that misled the model."
    )
    for claim in claims:
        p = claim.paragraph
        st.text(claim.answer)
        location = f" · Page {p.page}" if p.page else ""
        end = f"–{p.end_number:03d}" if hasattr(p, "end_number") else ""
        st.text(f"{p.filename}{location} · ¶ {p.number:03d}{end}")
        st.text(f"“{claim.quote}”")


def main() -> None:
    st.set_page_config(page_title="Folio · Local note search", layout="wide")
    st.html(ROOT / "style.css")
    with st.container(
        horizontal=True, wrap=False, vertical_alignment="center", key="nav"
    ):
        st.html(f"""
        <div class="brand">
          {icon("logo")}Folio
          <span class="local">
            {icon("lock")}Local only
          </span>
        </div>""")
        collection = st.selectbox(
            "Collection",
            ["Harborlight Radio", "My notes"],
            label_visibility="collapsed",
            width=200,
        )
        if collection == "My notes":
            st.button(
                "Reload notes", key="reload_notes", on_click=clear_private_indexes
            )

    demo = collection == "Harborlight Radio"
    try:
        index, warnings = collection_index(demo)
    except (OSError, ValueError):
        clear_private_indexes()
        st.html(
            '<p class="empty">Could not open this collection. Check folder access, links and UTF-8 encoding.</p>'
        )
        return

    filenames = sorted({p.filename for p in index.paragraphs.values()})
    files = len(filenames)
    count = len(index.paragraphs)
    label = "Fictional demo" if demo else "My notes"
    st.html(f"""
      <div class="hero">
        <div><h1>Search your notes</h1>
        <div class="summary">{label} &nbsp;·&nbsp; {files} file{"s" if files != 1 else ""}
        &nbsp;·&nbsp; {count} paragraph{"s" if count != 1 else ""}</div></div>
        {icon("illustration")}
      </div>""")
    for warning in warnings:
        st.html(f'<p class="skipped" role="status">{escape(warning)}</p>')
    if not count:
        folder = "notes" if demo else "private_notes"
        formats = (
            "UTF-8 .txt or .md files"
            if demo
            else "PDF, DOCX, or UTF-8 .txt and .md files"
        )
        st.html(
            f'<p class="empty">Add {formats} to <b>{folder}/</b> and refresh this page.</p>'
        )
        return

    filename = None
    if not demo and files > 1:
        selection = st.selectbox("Search in", ["All files", *filenames])
        if selection != "All files":
            filename = selection

    query, method = search_controls(demo)
    modes = {
        "Disabled": "original",
        "Rewrite query": "rewrite",
        "Search original and rewritten": "both",
    }
    choice = st.selectbox(
        "Query rewriting · experimental",
        list(modes),
        key="rewrite_mode",
        width=300,
        help="Optional local Qwen search. Answers always use your original question.",
    )

    def run(engine):
        return rewriting.search(
            engine, query, modes[choice], filename=filename, method=method
        )

    if not words(query) or len(query) > 500:
        st.html(
            '<p class="empty">Enter a word or question of up to 500 characters.</p>'
        )
        return

    try:
        if method in {"bm25", "combined", "reranked"}:
            with bm25_index(index, demo) as bm25:
                search = bm25
                if method != "bm25":
                    combined = CombinedIndex(bm25, embedding_index(index, demo))
                    search = (
                        RerankedIndex(combined) if method == "reranked" else combined
                    )
                result = run(search)
        elif method == "embeddings":
            result = run(embedding_index(index, demo))
        else:
            result = run(index)
    except RerankError:
        st.html(
            '<p class="empty">Reranking is unavailable. Check the local cross-encoder '
            "setup or switch to Combined.</p>"
        )
        return
    except (OSError, RuntimeError, MemoryError):
        if method not in {"embeddings", "combined", "reranked"}:
            raise
        st.html(
            '<p class="empty">Embeddings are unavailable. Check the local MiniLM '
            "setup and available memory, or switch to Keywords.</p>"
        )
        return
    except sqlite3.Error:
        st.html(
            '<p class="empty">BM25 is unavailable. Try Keywords or check '
            "that your Python installation includes SQLite FTS5.</p>"
        )
        return
    results = result.hits
    if result.change.status == "applied":
        with st.expander("Rewritten search query"):
            st.text(result.change.query)
    elif result.change.status != "disabled":
        st.caption(
            f"Using your original query. Rewrite status · {result.change.status}"
        )
    if not results:
        st.html(
            '<p class="empty"><b>No matches found.</b> Try fewer words or switch search methods.</p>'
        )
        return

    show_answer(query, [hit.paragraph for hit in results], index.paragraphs)
    st.html(f"""
      <div class="results">
        <h2>Top passages <span>{len(results)}</span></h2>
        <div>Check the source before relying on a match.</div>
      </div>""")
    terms = (
        words(query) if method in {"keyword", "bm25", "combined", "reranked"} else set()
    )
    for rank, hit in enumerate(results, start=1):
        st.html(result_card(hit, terms))
        show_context(index, hit.paragraph, rank)


if __name__ == "__main__":
    main()
