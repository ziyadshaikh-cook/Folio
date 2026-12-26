"""Folio — single-page local search."""

from base64 import b64encode
from html import escape

import streamlit as st

from retrieval import (
    DEMO,
    PRIVATE,
    ROOT,
    TOKEN,
    Hit,
    Index,
    load_notes,
    note_files,
    words,
)

EXAMPLE = (
    "When does the archive backup run and where should I return borrowed microphones?"
)
METHODS = {"Keywords": "keyword", "Literal phrase": "phrase"}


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


def result_card(hit: Hit, terms: set[str]) -> str:
    p = hit.paragraph
    title = highlight(p.heading, terms) or ("PDF passage" if p.page else "No heading")
    page = f'<span class="page">Page {p.page}</span>' if p.page else ""
    return f"""
    <article class="passage">
      <div class="meta">
        {icon("file")}
        <span class="file">{escape(p.filename)}</span>
        {page}
        <span class="number">· &nbsp; ¶ {p.number:03d}</span>
        <span class="score">Score {hit.score}</span>
      </div>
      <h3>{title}</h3>
      <p>{highlight(p.text, terms)}</p>
    </article>"""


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
        st.form_submit_button("Search", type="primary")

    with st.container(horizontal=True, key="options", vertical_alignment="center"):
        mode = st.segmented_control(
            "Search method",
            list(METHODS),
            default="Keywords",
            required=True,
            label_visibility="collapsed",
        )
        hint = (
            "One point per distinct matching word."
            if mode == "Keywords"
            else "The full phrase must appear exactly, ignoring case."
        )
        st.html(f'<div class="hint">{hint}</div>', width="content")
    return query.strip(), METHODS[mode]


def collection_index(demo: bool) -> tuple[Index, list[str]]:
    """Keep private documents only in this session, until files or collection change."""
    if demo:
        st.session_state.pop("private_index", None)
        return Index(load_notes(DEMO)), []

    signature = []
    for file in note_files(PRIVATE):
        stat = file.stat()
        signature.append((file.name, stat.st_size, stat.st_mtime_ns))
    cached = st.session_state.get("private_index")
    if cached is None or cached[0] != signature:
        warnings: list[str] = []
        with st.spinner("Reading your notes on this computer…"):
            index = Index(load_notes(PRIVATE, warnings=warnings))
        cached = (signature, index, warnings)
        st.session_state.private_index = cached
    return cached[1], cached[2]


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

    demo = collection == "Harborlight Radio"
    try:
        index, warnings = collection_index(demo)
    except (OSError, ValueError):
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
    if not words(query) or len(query) > 500:
        st.html(
            '<p class="empty">Enter a word or question of up to 500 characters.</p>'
        )
        return

    results = index.search(query, method, filename=filename)
    if not results:
        st.html(
            '<p class="empty"><b>No matches found.</b> Try fewer words or switch search methods.</p>'
        )
        return

    st.html(f"""
      <div class="results">
        <h2>Top passages <span>{len(results)}</span></h2>
        <div>Check the source before relying on a match.</div>
      </div>""")
    terms = words(query) if method == "keyword" else set()
    for hit in results:
        st.html(result_card(hit, terms))


if __name__ == "__main__":
    main()
