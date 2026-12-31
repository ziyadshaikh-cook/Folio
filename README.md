<img src="docs/folio-logo.svg" alt="Folio" width="72" height="72">

# Folio 2.0 · Local document search with cited answers

Search PDFs, Word documents, Markdown and text files on your computer. Folio shows up to three matching passages with the filename, paragraph and PDF page. You can also ask a local model to draft an answer with quotes.

[Quick start](#quick-start) · [Architecture](#architecture) · [Project structure](#project-structure) · [Results](#results) · [API](docs/v2-api.md)

## Quick start

With Docker Desktop running, open a terminal in the project folder.

```sh
docker compose up --build -d --wait
```

Open [Folio](http://127.0.0.1:8501) and search the **Harborlight Radio** demo for *When should I return borrowed microphones?* The [first result](notes/field.md#microphone-returns) gives the deadline and the return location. Keyword search needs no model.

For your own documents, put files directly in `private_notes/`, select **My notes** and click **Reload notes**. Scanned PDFs need a text layer. Keep Folio on a trusted computer. The local API has no login.

Stop with `docker compose down`. [Windows without Docker](docs/setup.md#run-on-windows) · [Local models](docs/setup.md#optional-offline-embeddings) · [Ollama answers](docs/setup.md#optional-local-answers)

## Architecture

![Streamlit and FastAPI share a local search service. It ranks passages from the selected files. Optional answer drafting checks each quote against its source.](docs/folio-architecture.svg)

[Walk through a search](docs/start-here.md) · [Ranking methods](docs/search.md) · [Design and performance](docs/v2-handoff.md)

## Project structure

```text
Folio/
├── app.py                 Streamlit interface
├── api.py                 Local HTTP API
├── service.py             Collection and search selection
├── document_readers.py    PDF and Word parsing
├── retrieval.py           Passage indexing and keyword search
├── pipeline.py            Answer drafting and verification
├── notes/                 Fictional demo
├── private_notes/         Your files, ignored by Git
├── evaluation/            Question sets and frozen settings
├── benchmarks/            Results and comparisons
├── tests/                 Automated checks
└── docs/                  Setup and technical guides
```

## Results

In the [30-question evaluation](docs/v2-release.md), keyword search found all required evidence for **22 of 25 answerable questions**. Folio still declined to answer 15 of those 22. Check the passages even when you see “not in the notes.”

| Outcome | Count |
|---|---:|
| Fully correct answers | 5 of 25 |
| Partially correct answers | 2 of 25 |
| Refusals despite available evidence | 18 of 25 |
| Correct refusals when evidence was absent | 5 of 5 |

[Run the tests](docs/verification.md#verify-locally) · [Benchmark data](benchmarks/v2/final-summary.json)
