"""Folio — single-page local search."""

from base64 import b64encode
from html import escape

import streamlit as st

from retrieval import ROOT, TOKEN, Hit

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
    title = highlight(p.heading, terms) or "No heading"
    return f"""
    <article class="passage">
      <div class="meta">
        {icon("file")}
        <span class="file">{escape(p.filename)}</span>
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
