<img src="docs/folio-logo.svg" alt="Folio logo: folded pages forming an F" width="84" height="84">

# Folio 2.0 · Local document search with cited answers

Folio searches PDFs, Word documents, Markdown and text files on your computer. Start with keyword search, compare it with semantic search, or combine their rankings. Each result shows the source file, paragraph and, for PDFs, page number. Optional local answer drafting shows the quotes behind each claim.

**[Quick start](#quick-start)** · [Try the demo](#try-the-demo) · [Your documents](#use-your-own-notes) · [Architecture](#architecture) · [Project structure](#project-structure) · [API](#search-from-a-notebook) · [Results](#final-evaluation)

## Final evaluation

**Search found all required evidence for 22 of 25 answerable questions. Folio displayed an answer for seven.** In 15 cases, the right passages appeared in the top three but Folio still declined to answer. If the app says “not in the notes,” check the passages before concluding that the information is missing.

| Result from one 30-question run | Count | Rate |
|---|---:|---:|
| All required passages in the top three | 22 of 25 answerable | 88% |
| Answer received full credit | 5 of 25 answerable | 20% |
| Answer received partial credit | 2 of 25 answerable | 8% |
| Declined despite available evidence | 18 of 25 answerable | 72% |
| Correctly declined when evidence was absent | 5 of 5 unanswerable | 100% |

One reviewer graded all seven displayed answers. The run used Keywords and Qwen 2.5 0.5B on CPU against five fictional notes. Median server response time was **0.76 seconds**. See the [results, limitations and frozen settings](docs/v2-release.md) or [aggregate JSON](benchmarks/v2/final-summary.json).

## Quick start

Choose Docker Desktop to run the app and API together, or use Python 3.12 to run the app directly on Windows. Both options include the five fictional **Harborlight Radio** notes. Keywords, BM25 and Literal phrase work without a model.

If you don't have a copy yet, clone the repository and open the project folder.

```sh
git clone https://github.com/ziyadshaikh-cook/Folio.git
cd Folio
```

### Docker Desktop

Start Docker Desktop in Linux container mode. Once the engine is running, run this from the project folder.

```sh
docker compose up --build -d --wait
```

Open [Folio](http://127.0.0.1:8501) or check the [API status](http://127.0.0.1:8001/health). The first build downloads the base image and dependencies. Both services read your documents through a read-only mount. You can add files without rebuilding the image.

Run `docker compose down` to stop both services. For custom ports or the optional CPU model image, see [Docker setup](docs/setup.md#start-the-app-and-api-together-with-docker-desktop) and [Compose options](docs/v2-api.md#docker-desktop).

### Run on Windows

With Python 3.12 installed, open PowerShell in the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [Folio on this computer](http://127.0.0.1:8501). Press **Ctrl+C** in the terminal to stop it. If the port is busy, add `--server.port=8502` to the last command and open port 8502 instead. The [Windows guide](docs/setup.md#run-on-windows) covers smaller installs and upgrades.

## Try the demo

1. Select **Harborlight Radio** and **Keywords**. The collection should show five files and 40 paragraphs.
2. Ask **When should I return borrowed microphones?** Press Enter or click **Search**.
3. Open the first result, [field.md · ¶ 007](notes/field.md#microphone-returns). It gives both the location and the deadline.

> Return borrowed microphones to the blue locker by noon on Monday. Coil each cable loosely before packing it.

![A microphone return question leads through local passage ranking to the blue locker rule in field.md, paragraph 007.](docs/folio-passage-retrieval.svg)

Try **When must rented mics come back?** The meaning is the same, but the words have changed. Compare Keywords with Embeddings if you have MiniLM installed. For a comparison without a model, ask **Where can I park my bike?** and switch from Keywords to BM25. The bike parking paragraph moves into first place.

[Follow the question through the code](docs/start-here.md) · [More demo searches](docs/setup.md#try-the-demo)

## Use your own notes

Put files directly in [`private_notes/`](private_notes/). Choose **My notes** in the top-right menu and click **Reload notes**. If the header still says **Fictional demo**, you're searching the samples in [`notes/`](notes/).

| File type | What to expect |
|---|---|
| PDF | Folio reads embedded text. Page 1 is the first page of the file, including any cover. Scans need a text layer because Folio doesn't run OCR. |
| Word (`.docx`) | Folio reads body paragraphs, headings and top-level table rows. Use paragraph numbers because Word pagination varies by layout. |
| Markdown and plain text | Save as UTF-8. Blank lines separate paragraphs. Markdown headings such as `## Equipment` give the following paragraphs a title. |

With multiple searchable files, choose a book under **Search in** or leave **All files** selected to search the current collection. Open **Surrounding paragraphs** to read more context. For a PDF, this stays on the same page and leaves the ranking unchanged.

If a file is missing, check that it sits directly in the folder and opens without a password. Folio skips subfolders, linked files, legacy `.doc` files and unreadable documents. See [file limits and troubleshooting](docs/setup.md#use-your-own-notes).

**Privacy.** Only an empty placeholder in `private_notes/` ships with the repository. Git ignores your documents and the local vector cache. Cached vectors in `.folio-cache/` are unencrypted and can remain after you remove a file. Keep both folders out of shared backups. The app and API have no login, so keep them on a trusted computer and avoid forwarding their ports.

## Architecture

The Streamlit app and FastAPI server call the same Python search functions. Typing a question in the app goes straight to those functions. A script or notebook can reach them over HTTP. The final evaluation used that API path.

![Folio architecture showing the Streamlit and FastAPI entry points, selected documents, ranked passages, optional local drafting and citation checks.](docs/folio-architecture.svg)

1. **Read the selected files.** Folio splits each file into passages and keeps the filename, heading, paragraph number and PDF page with the text.
2. **Rank the passages.** The selected search method returns up to three matches. A result like `field.md:007` means the seventh paragraph of that file.
3. **Draft an answer on request.** Folio selects sentences from the results and sends them with the question to a local Ollama model.
4. **Check each citation.** Folio compares the draft with the supplied sentences. If a check fails, the passages stay visible so you can inspect the source.

[Full design and source references](docs/v2-handoff.md#how-a-request-moves) · [Profiling and load tests](docs/v2-performance.md)

## Project structure

Every top-level folder in a fresh clone is shown below. The main entry points are `app.py` for the interface and `api.py` for HTTP requests.

```text
Folio/
├── .github/workflows/       GitHub Actions checks on Windows
├── .streamlit/              Local server and theme settings
├── assets/                  App logo, illustrations and icons
├── baseline/                Original keyword and phrase results
├── benchmarks/              Search comparisons and experiment reports
│   └── v2/                  Answer reviews, timings and final results
├── docs/                    Setup, architecture, API and evaluation guides
├── evaluation/              Question sets, answer keys and frozen settings
│   └── validation/          Separate validation questions and sample notes
├── notes/                   Five fictional Harborlight Radio files
├── private_notes/           Empty folder for your own documents
├── tests/                   Automated tests and fixtures
├── app.py                   Streamlit interface
├── style.css                Interface styling
├── api.py                   Search, answer, health and metrics endpoints
├── service.py               Collection, file scope and search method
├── document_readers.py      PDF and Word text extraction
├── retrieval.py             Passage IDs, keyword index and phrase search
├── pipeline.py              Answer drafting and verification
├── Dockerfile               Base and optional CPU model images
├── compose.yaml             Local app and API services
├── compose.models.yaml      Optional local model support
├── requirements*.txt        Base, development, model and locked dependencies
└── README.md                This guide
```

The other Python files are grouped here by the part of Folio they implement.

| Area | Modules |
|---|---|
| Ranking and query rewriting | [bm25.py](bm25.py), [embeddings.py](embeddings.py), [combined.py](combined.py), [rerank.py](rerank.py), [rewriting.py](rewriting.py) |
| Sentence selection, model calls and safeguards | [answer_context.py](answer_context.py), [answers.py](answers.py), [protection.py](protection.py), [refusal.py](refusal.py) |
| Practice and validation | [evaluate.py](evaluate.py), [compare.py](compare.py), [experiments.py](experiments.py), [evaluate_answers.py](evaluate_answers.py), [evaluate_filter.py](evaluate_filter.py), [evaluate_rewriting.py](evaluate_rewriting.py), [rag_eval.py](rag_eval.py) |
| Performance and release checks | [profiling.py](profiling.py), [load_test.py](load_test.py), [answer_parity.py](answer_parity.py), [release_runner.py](release_runner.py) |

## How ranking works

| Method | When to use it | How it ranks passages |
|---|---|---|
| **Keywords** (default) | You know a few words from the source. | Counts each distinct matching word once across the heading and text. |
| **Literal phrase** | You remember the exact phrase. | Looks for the whole phrase, ignoring case. Word order, punctuation and internal spaces matter. |
| **BM25** | A rare term matters more than common words. | SQLite FTS5 weighs word frequency and passage length. |
| **Embeddings** | Your question uses different wording. | MiniLM represents each passage and question as a vector. Cosine similarity measures how closely they match. |
| **Combined** | You want to use both wording and meaning. | Adds points based on each passage's position in the BM25 and Embeddings lists. |
| **Reranked** | You want a second model to examine the shortlist. | A cross-encoder scores the question alongside each of the first 20 Combined results. |

For example, under Keywords, repeating “microphones” three times still earns a passage one point for that word. Ties go to the earlier paragraph ID in alphabetical order. Scores use different scales across methods. A similarity of 0.8 doesn't mean the answer has an 80% chance of being correct.

### Optional offline models

Start with the [MiniLM setup](docs/setup.md#optional-offline-embeddings) for Embeddings and Combined. For Reranked, also download the [cross-encoder](docs/setup.md#optional-offline-reranking). Both guides include the pinned download commands. After setup the models run locally on CPU. Folio reuses vectors for unchanged files and rebuilds them when the text or model changes.

[Query rewriting](docs/v2-rewriting.md) can search a local paraphrase or combine its ranking with the original question. It starts off. Folio keeps the original question for answer drafting, even if you search with a rewrite.

[Ranking formulas, limits and cache behavior](docs/search.md#how-ranking-works)

## Optional local answers

Install [Ollama](https://ollama.com/download/windows) and download an answer model once.

```sh
ollama pull qwen2.5:0.5b
```

Keep Ollama running. Search, choose the installed model and select **Draft answer locally**. To try Llama 3.2 instead, run `ollama pull llama3.2`. With Docker Desktop, the containers need to reach Ollama at `host.docker.internal:11434`.

By default, Folio sends sentences from the first result, adding the second for questions with “and” or multiple question marks. All three hits remain visible. Two optional controls change how Folio uses the evidence.

- **Include nearby sentences** adds context from adjacent paragraphs in the same file and, for PDFs, on the same page.
- **Try correcting sentence citations** checks whether exactly one other sentence supplied from the cited paragraph supports a copied phrase.

Folio checks quoted text, topic words, policy codes and numbers. **“Not in the notes”** means Folio couldn't verify an answer from the selected text. The answer may still appear further down the page or in another result.

Instructions inside a document can also mislead a model. Folio screens likely instructions before drafting, while keeping the original search results visible. In the [filter experiment](benchmarks/filter-report.md), one invented name still passed. Read the quote in context before relying on a claim.

[Answer settings and limitations](docs/setup.md#optional-local-answers)

## Search from a notebook

With Docker running, use port **8001**. For a native Windows install, start the API in a separate PowerShell terminal and use port **8000**.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Run this example in Python on the same computer with `requests` installed.

```python
import requests

base_url = "http://127.0.0.1:8001"  # Use 8000 for the native API
response = requests.post(
    f"{base_url}/search",
    json={
        "collection": "harborlight",
        "query": "When should I return borrowed microphones?",
    },
    timeout=60,
)
response.raise_for_status()
data = response.json()
for hit in data["results"]:
    print(hit["filename"], hit["number"], hit["text"])
for warning in data["warnings"]:
    print(warning)
```

Use `"collection": "private"` and add `"filename": "your-book.pdf"` to limit a search to one document. Add `"retrieval": "bm25"` to change the ranking. Send the same request to `/answer` for a local draft with citations.

The [API guide](docs/v2-api.md) covers request fields, errors, `/health` and `/metrics`. The API retains the tested build identifier `2.0.0-rc.1` in its health response.

## Retrieval evaluation

During development, Folio searched two fictional collections. A question counts as a hit only if **every required paragraph** appears in the first three results. For a question about a backup time and a return location, finding only the time counts as a miss.

| Method | Practice · 11 answerable | Validation · 30 answerable |
|---|---:|---:|
| [Keywords](baseline/README.md) | 7/11 | 17/30 |
| [BM25](benchmarks/bm25.md) | 8/11 | 20/30 |
| [Embeddings](benchmarks/embeddings.md) | 11/11 | 29/30 |
| [Combined](benchmarks/combined.md) | 9/11 | 25/30 |
| [Reranked](benchmarks/reranked.md) | 10/11 | 28/30 |

Embeddings found the most complete evidence on validation. It also returned passages for all 12 questions whose answers were absent. A related passage can still leave the question unanswered.

### End-to-end answer evaluation

The [112 development evaluations](benchmarks/v2/answers/review.md) covered 14 practice and 42 validation questions in two modes. One mode used search results. The other supplied the known evidence directly to help identify errors after retrieval.

For example, on a [two-part practice question](benchmarks/practice-answers-qwen.json), search found the microphone rule and the backup schedule. The model cited the microphone sentence for the backup time. Verification withheld the draft even when the correct passages were supplied directly.

The separate [final evaluation](docs/v2-release.md) sent each of 30 reserved questions through the local API once, using Keywords and the original questions. The notes were familiar from practice. These results don't measure performance on personal books or scanned PDFs.

[Grading rubric](docs/v2-evaluation.md) · [Practice baseline](docs/search.md#original-practice-baseline) · [Metric definitions](docs/search.md#how-to-interpret-the-metrics)

## Verify locally

From the project root with the Windows development environment installed, run the same lint, formatting and test checks used by GitHub Actions.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip check
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m pytest -q -rs tests
```

Tests use fictional documents and local fixtures for Ollama. Optional model tests can skip when weights are missing. To reproduce the practice baseline, run `& $python evaluate.py`. To compare Keywords and BM25 on practice and validation, run `& $python -B compare.py`. Both print JSON and leave saved results unchanged.

[Coverage and verification commands](docs/verification.md#verify-locally) · [Release checks and rollback](docs/v2-handoff.md) · [GitHub Actions](.github/workflows/ci.yml)
