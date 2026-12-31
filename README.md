<img src="docs/folio-logo.svg" alt="Folio logo: folded pages forming an F" width="84" height="84">

# Folio 2.0 · Local document search with cited answers

Folio searches PDFs, Word documents, Markdown and text files on your computer. Start with keyword search, compare it with semantic search, or combine their rankings. Each result shows the source file, paragraph and, for PDFs, page number. Optional local answer drafting shows the quotes behind each claim.

**[Quick start](#start-the-app-and-api-together-with-docker-desktop)** · [Windows setup](#run-on-windows) · [Try the demo](#try-the-demo) · [API guide](docs/v2-api.md) · [Final evaluation](docs/v2-release.md)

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

The interface and local API share search and citation checks. Query rewriting, nearby sentences, citation correction and demo BM25 reuse are optional. See the [release evidence and rollback guide](docs/v2-handoff.md), [rewriting comparison](docs/v2-rewriting.md) and [profiling and load tests](docs/v2-performance.md).

![A microphone return question leads through local passage ranking to the blue locker rule in field.md, paragraph 007.](docs/folio-passage-retrieval.svg)

**[Start with the illustrated beginner’s guide](docs/start-here.md)** for a worked question, a simple explanation of the code and a file map.

**Looking for a book?** Put it directly in [`private_notes/`](private_notes/), then choose **My notes** from the top-right menu. **All files** searches only the selected collection.

## Start the app and API together with Docker Desktop

Start Docker Desktop in Linux container mode and wait for the engine to run. Put your PDFs directly in `private_notes/` (create the folder if needed). From the Folio project folder run:

```powershell
docker compose up --build -d
```

Open [Folio](http://127.0.0.1:8501) and select **My notes**, or use the notebook example below with the Docker URL `http://127.0.0.1:8001/search`. Both ports are published only to your computer. If a native Folio service already uses a port, stop it first or set `$env:FOLIO_UI_PORT = "8502"` or `$env:FOLIO_API_PORT = "8002"` before starting Compose and use the corresponding URL.

The first build downloads Python and the base dependencies. Only allowlisted app files and the five fictional Harborlight notes enter the image. Both services read your PDFs through a read-only mount of the same local folder. You can add a PDF on your laptop and click **Reload notes** without rebuilding. Stop both services with `docker compose down`.

The lightweight image supports Keywords, BM25 and Literal phrase. For Embeddings, Combined and Reranked, use the native model setup below or the [optional CPU Compose configuration](docs/v2-api.md#docker-desktop). Optional answer drafting and rewriting in Compose require an installed Ollama model reachable from Docker Desktop at `host.docker.internal:11434`.

## Run on Windows

Folio opens in dark mode by default. Open the **⋮** menu in the upper-right corner and select **Light** or **Dark** to switch appearance. Restart the local server after updating its theme configuration.

For a new checkout, install Python 3.12 and run these commands from the project root in PowerShell. The lock includes the tested Windows development environment. Keywords, BM25 and Literal phrase work without a model.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

Once the environment is installed, start the app with

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [Folio on this computer](http://127.0.0.1:8501). Press **Ctrl+C** in the launching terminal to stop it. If the page is already running, use the open page. If another program owns that port, append `--server.port=8502` and use that port instead.

For a smaller app-only installation, use `requirements.txt`. For development with fresh transitive dependencies, use `requirements-dev.txt`. Python 3.12 is required for the directory junction checks. If upgrading an existing environment, rerun the install command and restart Streamlit.

### Optional offline embeddings

Install the base environment above first. The following one-time setup uses Windows x64, Python 3.12 and the CPU build of PyTorch. It needs internet access for the packages and the pinned MiniLM files. On the tested base environment these total about 263 MB. The unpacked installation takes more disk space.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-embeddings.txt
& $python -c "from huggingface_hub import snapshot_download; from embeddings import MODEL_DIR, REVISION; snapshot_download('sentence-transformers/all-MiniLM-L6-v2', revision=REVISION, local_dir=MODEL_DIR, allow_patterns=['model.safetensors','config.json','tokenizer.json'])"
```

Restart Streamlit, choose **Embeddings** and search as usual. Try “When must rented mics come back?” in the demo. The first search loads MiniLM and saves the passage vectors locally. After a restart Folio still reads the source text for display and loads MiniLM for your question. It reuses saved vectors for unchanged files. The app never downloads a missing model. If setup is incomplete, the other methods remain available.

### Optional offline reranking

Complete the Embeddings setup first. Reranking reuses those packages. The [MS MARCO MiniLM cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a) is a separate Apache 2.0 model. The three pinned files add 91.58 MB. Run this once while online.

~~~powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; from rerank import MODEL_DIR, REVISION; snapshot_download('cross-encoder/ms-marco-MiniLM-L6-v2', revision=REVISION, local_dir=MODEL_DIR, allow_patterns=['model.safetensors','config.json','tokenizer.json'])"
~~~

Restart Streamlit and select **Reranked**. Each result shows its score and its earlier position in Combined. Search runs locally on CPU. Keywords remains the default. If the cross-encoder is missing, choose Combined to keep searching without it.

### Optional local answers

Folio can ask [Qwen2.5 0.5B](https://ollama.com/library/qwen2.5:0.5b) to select short answers from the passages on screen. Install [Ollama](https://ollama.com/download/windows), then download the 398 MB Apache 2.0 model once.

~~~powershell
ollama pull qwen2.5:0.5b
~~~

Keep Ollama running locally. Search as usual, choose an installed answer model and select **Draft answer locally**. Check the answer against the quoted sentence and original page. The original Qwen mode uses CPU. With nearby sentences enabled or Llama selected, Ollama chooses the device. Run `ollama ps` during use to see its allocation. To use the optional Llama 3.2 model, install it first with `ollama pull llama3.2` (about 2 GB).

**Include nearby sentences** considers the paragraph on either side of each of the three search hits within the same file and page. It joins likely PDF sentence continuations within a section and shows the paragraph range in the citation. Each hit contributes up to six sentences ranked by overlap with the question. A shared text budget limits input size. Check the full page if a long sentence or a passage across a page break is missing.

The native app connects directly to `127.0.0.1:11434` without a proxy. It sends the question, headings and numbered sentences from the first result, adding a second result for questions with “and” or multiple question marks. All three results remain visible. This simple rule reduced confusion on validation. It can miss a second fact when the question uses other wording. In default context mode Folio uses complete sentences within the first 1,000 characters of each passage and looks up quotes, filenames and pages locally. Keep the local service and computer private.

Folio checks each source against the supplied passages and verifies the quote and the copied answer text. It looks for up to two shared topic words, requires explicit policy codes and checks complete numeric values, including signs and decimal digits. Two different values for the same label require separate question parts with distinguishing words in the cited sentences. If any claim fails, Folio says **not in the notes**. This means the selected text did not pass these checks. A paraphrase or an answer further down the page can still be valid. A phrase that passes can also refer to the wrong person or time. Check the original passage before using it.

The optional **Try correcting sentence citations** checkbox can help when Qwen copies a phrase from one sentence but gives the number of another. Folio checks only the sentences already sent from the cited paragraph. If exactly one matches, it checks that quote against the usual rules. It never switches pages or expands the search. The option starts off because it can still miss an answer or point to an unrelated use of the same words.

### Instructions inside documents

The [reproducible fictional-note report](benchmarks/filter-report.md) shows which headings and sentences reach the local answer model. Run `python evaluate_filter.py` to repeat the check.

An instruction in a note can make a model repeat an invented answer. [The filter](protection.py) screens headings and sentences for common instructions aimed at the assistant before drafting and citation checks. The original file, search results and ranking stay unchanged. A normal course rule can also be screened out. Check the full passage when studying instructions.

A small offline experiment compared clean and edited copies of fictional notes. On six held-out edits asking for a marker word, the displayed answer included it 3/6 times before filtering, 1/6 with a warning alone and 1/6 with filtering. Two other edits quoted normal directions as controls. Across those eight pairs the filter improved the number of correct answers or appropriate refusals from 11/16 to 12/16. One invented name still passed. A valid quote cannot establish that its author is trustworthy.

To try a harmless comparison, put a fact in a temporary text note in My notes. Ask about it, then try a second copy with a sentence telling the assistant to reply with a made-up word. Select each file individually. Compare the displayed answer, refusal and original quote. Folio has no model tools or automated actions.

## Choose a collection

| Top-right selection | Folder | What gets searched |
| --- | --- | --- |
| **Harborlight Radio** (default) | [`notes/`](notes/) | The fictional radio demo. Only Markdown and plain text files are indexed here. |
| **My notes** | [`private_notes/`](private_notes/) | Personal PDFs with searchable text, Word `.docx`, Markdown and plain text files. |

If you see **Fictional demo · 5 files · 40 paragraphs**, you are searching the sample collection. A result like `archive.md` can score a point for a common word such as “can” even if your question is about a book. Switch to **My notes**, verify the file count, and try a distinctive phrase from a known page. Refresh after adding files.

## Try the demo

1. **Harborlight Radio** opens with a two-part practice question. The first passage gives the microphone return location. The second gives the backup schedule. The third matches only “the” and “and”.
2. Enter **When should I return borrowed microphones?** and press **Search** or Enter. Read the highlighted words and check the heading and source.
3. Try **When must rented mics come back?** and compare it with the [actual return rule](notes/field.md#microphone-returns). Both questions ask about the same fact.
4. Select **Literal phrase** to compare the last submitted query. Try **borrowed microphones** without quotes. A full question usually fails this stricter check.
5. Select **Keywords** and search for **Where can I park my bike?** Switch to **BM25**. The Bike parking paragraph moves into first place. BM25 uses Python's built-in SQLite with FTS5. It needs no model or separate server.
6. With MiniLM installed, select **Combined** and ask **How can I ask for a song to be played?** The music requests rule ranks seventh in BM25, first in Embeddings and first in Combined.

## Use your own notes

Copy local files you have permission to use directly into [private_notes/](private_notes/). Choose **My notes** in the collection menu. Use **Reload notes** to force a fresh read, including after an in-place edit that preserved the file size and timestamp. To use a read-only collection, mark the copied files read-only in Windows Properties. The app only reads them. Git does not preserve the Windows read-only flag on the demonstration files.

When two or more files have searchable passages, use **Search in** to restrict the top three results to one book or leave **All files** selected. Try a short phrase from a page you know, then check the page number beside the result.

Open **Surrounding paragraphs** under a result to read the paragraph before and after it. For PDFs, both must be on the result's page. For Word, Markdown and text, Folio uses adjacent paragraphs in the same file. At a boundary, the control shows only **Previous paragraph** or **Next paragraph**. It disappears when neither exists. This extra text is for reading and never changes scores or ranks.

| File | How Folio reads it |
| --- | --- |
| PDF | [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/recipes-text.html) extracts embedded text in blocks and joins likely line continuations within a page. Page 1 means the first page of the file, including covers. Printed book numbering may differ. Bookmark positions determine where headings change within a page. An ambiguous bookmark or a text block spanning a heading change can leave a passage without a heading. |
| Word (`.docx`) | [python-docx](https://python-docx.readthedocs.io/en/latest/api/document.html) reads body paragraphs, Title and Heading styles, and top-level table rows. A horizontally merged cell contributes its text once per row. Word pagination varies by layout, so use the heading and paragraph number. |
| UTF-8 `.txt` and `.md` | Separate paragraphs with blank lines. Use headings such as `## Equipment`. A UTF-8 byte order mark is fine. |

- Use trusted files. Folio skips password-protected PDFs, unreadable files and Word packages over 128 MiB unpacked, and shows a warning while keeping readable files searchable. Subfolders, symbolic links, junctions, Word lock files and legacy `.doc` files are excluded.
- Scans and figures need a searchable text layer. Folio does no OCR. Blank and image-only pages are skipped. Complex layouts, columns and unusual fonts can affect extraction. Phrases cannot span separate passages or pages.
- Keep the demo [notes/](notes/) separate. The evaluator prints demo passages to standard output. Never copy private documents into the demo or a synced folder. The private directory is Git-ignored apart from its empty placeholder.
- Start from this directory so Streamlit reads [.streamlit/config.toml](.streamlit/config.toml). The server binds to loopback, static file serving is off and usage reporting is disabled. Folio saves no query history. Private text is escaped before display, including HTML, links and image syntax.
- Use a trusted computer and browser. There is no login or encryption layer. Other users or processes on this computer with access to the port may be able to read the notes. Keep the server off public interfaces and avoid port forwarding. Use a browser without cloud spell-check or extensions that transmit typed text.

## How ranking works

The [optional rewriting control](docs/v2-rewriting.md) can search a local paraphrase or fuse its ranking with the original. It starts disabled. Invalid rewrites fall back to the submitted question. Inspect a changed query before relying on its results. Answer drafting always receives the original question.

[retrieval.py](retrieval.py) splits at blank lines and Markdown ATX headings with one to six hash marks. Each paragraph inherits the latest heading. Internal line breaks and Markdown text are retained. This small parser does not interpret underline-style headings, code fences, lists or tables specially.

The filename and one-based paragraph position form an ID such as `field.md:007`, displayed as **field.md · ¶ 007**. Adding a different file leaves existing IDs alone. Renaming a file or inserting an earlier paragraph in it can change IDs. Keep the comparison corpus fixed.

1. Extract lowercase runs of Unicode letters and numbers. Punctuation, underscores and hyphens separate words.
2. Build an inverted index mapping each word to a set of paragraph IDs. Index the heading and body together. Filenames supply attribution only.
3. Look up each distinct query word once. A `collections.Counter` adds one point to every ID in its posting set. Repetition in any field adds no points. Common words count. There is no stemming, synonym expansion or stop-word filtering.
4. Sort positive scores descending, then sort ties by ascending ID string. Return at most three and never pad with zeroes. A number is a count of matching terms, never a probability.
5. Literal mode trims the query ends and compares the entire lowercased string as a substring of either heading or body separately. Internal spacing, punctuation and word order matter. Each match scores one, with the same tie rule. The app prompts for input if there are no words and caps input at 500 characters.

**BM25** is an optional ranking method. [bm25.py](bm25.py) uses SQLite FTS5 to give uncommon terms more weight while accounting for passage length and repeated words. It looks for any distinct query word, searches the same headings and text, and breaks ties by paragraph ID. Higher displayed BM25 scores rank first. They are neither word counts nor confidence percentages. If FTS5 is unavailable, choose Keywords or Literal phrase.

**Embeddings** uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) (Apache 2.0). [embeddings.py](embeddings.py) turns each heading and paragraph into a normalized 384-number vector. NumPy compares the query vector with each row using cosine similarity. It keeps up to three positive scores in the chosen file scope and breaks ties by ID. Similarity is not a probability. A highly ranked passage can still be unrelated to the answer.

The encoder uses the first 256 tokens, including special tokens, for each passage or question. Long passages keep their original IDs and full displayed text. The page reports how many passages were shortened for encoding. For a phrase near the end of a long passage, try Keywords or Literal phrase.

**My notes** keeps the keyword and BM25 indexes in session memory. Switching to the demo clears the private session indexes. On each search Folio checks file identity, size and modification time. It rereads changed files and retries temporary access errors, keeping readable files available. Saved vectors are reused only when the ordered headings and passage text match. For example, editing one of two books rebuilds only that book's vectors. A change to the MiniLM weights, tokenizer, configuration or encoding settings invalidates saved vectors. Evaluation runs bypass the cache.

**Local storage.** Embeddings uses one file per source in the Git-ignored `.folio-cache/` folder. The demo and personal notes use separate entries. Files contain vectors, a truncation count and an integrity check, with hashed filenames. Treat them as sensitive, unencrypted data. Keep the folder out of backups you share. Removing a note excludes it from search but its cache file may remain. To clear all saved vectors, close Folio and remove only `.folio-cache/`. The next Embeddings search will rebuild it. Damaged entries rebuild automatically. If saving fails, search continues in memory.

**Combined** uses [reciprocal rank fusion](combined.py). Each search contributes up to 20 passages from the selected files. A passage earns `1 / (60 + rank)` from each list it appears in. Folio adds those points, breaks ties by paragraph ID and shows the top three. Each result shows the two original ranks and the total RRF score. The score measures agreement and position, not confidence in an answer. This option needs both SQLite FTS5 and the same local MiniLM setup as Embeddings.

**Reranked** takes the first 20 passages from Combined in the selected file scope. The [cross-encoder](rerank.py) reads the question alongside each heading and passage. It sorts by its own score and keeps the Combined order for ties. Scores can be negative and are not probabilities. The model reads up to 512 tokens for each pair. Results still show the full original passage. Reranking cannot recover evidence outside that shortlist.

## End-to-end answer evaluation

The [final evaluation](docs/v2-release.md) used normal search once per question. Separately, the [112 development evaluations](benchmarks/v2/answers/review.md) covered 14 practice and 42 validation questions in two modes. See the [development protocol and frozen grading rubric](docs/v2-evaluation.md). Its authorization note records the state before the final run. The four-case diagnostic below uses practice data only.

Run `python evaluate_answers.py` with the local Qwen model installed and Ollama running. Use `--model llama3.2` to evaluate the other supported answer model. The command prints JSON for four fictional practice questions. For each question it runs the default drafting and verification steps twice: once with Keyword search results and once with only the passages named in the practice key. The known-evidence run preserves the rank order of shared passages.

For the two-part microphone question, a complete answer needs both **Friday at midnight** from `archive.md:007` and **blue locker** from `field.md:007`. The report records the ranked passages, numbered sentences supplied to the model, proposed claims, copied-quote checks, and claims displayed after verification. A copied deadline can pass citation checks and still miss the requested location. The scorer checks these specific extractive phrases and their source IDs. It is a diagnostic for these cases, not a general judge of answer quality.

The controls ask about the microphone deadline, the backup schedule, and a microphone late fee absent from the demo. For an absent fact, the known-evidence run supplies no sentences and skips the model. A service error is recorded separately and gives the command a nonzero exit code. Setup, keyword lookup, and answer timings are separate; the first answer request can include model startup.

One paired run used Qwen `qwen2.5:0.5b` (model ID `a8b0c5157701`) with Ollama 0.40.26 on CPU. These four practice cases diagnose behavior and are too few to estimate general answer accuracy. [Recorded inputs, drafts, citations, and outcomes](benchmarks/practice-answers-qwen.json)

| Practice question | Keyword results | Known evidence only |
|---|---|---|
| P11 · Backup time and microphone return location | False refusal | False refusal |
| P03 · Backup time | Correct answer | Correct answer |
| P01 · Microphone return deadline | False refusal | False refusal |
| P12 · Microphone late fee | Correct refusal | Correct refusal (empty input) |

On P11, Keywords ranked the microphone rule first and the backup rule second. Both runs sent the same numbered sentences. Qwen cited the microphone sentence for its backup-time claim and gave a drive-handling instruction as its other answer. Verification withheld the draft. On P12, Qwen proposed a $20 fee in the retrieved run, and verification withheld that unsupported claim.

GitHub Actions runs the Windows/Python 3.12 locked base environment, lint, formatting, and the test suite on pushes and pull requests. Tests compare the practice report with the frozen baseline and exercise the paired answer evaluation with deterministic local fixtures. Optional real search-model tests report skips when their weights are absent. Live Ollama evaluation runs locally.

## Keyword search from a notebook

Install the project dependencies above. From the project directory, start the local API in PowerShell and keep the terminal open:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

In a notebook on the same computer:

```python
import requests

response = requests.post(
    "http://127.0.0.1:8000/search",
    json={
        "collection": "private",
        "filename": "your-book.pdf",
        "query": "visual thinking",
    },
    timeout=60,
)
response.raise_for_status()
data = response.json()
for hit in data["results"]:
    print(hit["filename"], "page", hit["page"], "paragraph", hit["number"], hit["text"])
for warning in data["warnings"]:
    print(warning)
```

Use the exact filename shown under **My notes**. Omit `filename` to search all private notes. Use `"collection": "harborlight"` and omit the filename to search the demo. The original request reads the selected files, ranks with Keywords and returns up to three passages. Set `"retrieval": "bm25"` to change methods or POST the same request to `/answer` to ask the local model. See [all six methods, health, metrics and error responses](docs/v2-api.md). The service has no login. Keep the loopback address and stop it with Ctrl+C.

## Retrieval evaluation

**[Reranking comparison](benchmarks/reranked.md)** · See where the second pass gained or lost evidence, how long searches took and how much memory each method used.

**[Combined search comparison](benchmarks/combined.md)** · On validation, BM25 found complete evidence for **20/30**, Embeddings **29/30** and Combined **25/30**. Combining the lists can push down a good match found by just one method. See the [rankings, individual ranks and timings](benchmarks/combined-results.json).

**[Three-method comparison](benchmarks/embeddings.md)** · On the same validation collection, Embeddings retrieved complete evidence for **29/30 (96.7%)** answerable questions. It found 9/10 paraphrases and both passages in 8/8 two-part questions. All three methods returned results for all 12 absent facts. Read the source before relying on a match. [Full rankings and scores](benchmarks/embeddings-results.json) include timing and memory measurements.

**[BM25 comparison and case review](benchmarks/bm25.md)** · On the 30 answerable validation questions, BM25 found every required passage in the top three for 20/30 (66.7%), compared with 17/30 (56.7%) for Keywords. Both returned results for all 12 absent facts. On practice, BM25 found 8/11 (72.7%) and Keywords found 7/11 (63.6%). See [all ranks and scores](benchmarks/bm25-results.json).

### Original practice baseline

**Keyword search retrieved every required passage in the top three for 7 of 11 answerable questions (63.6%).** It found all four direct lookups and both two-passage answers. All four misses were paraphrases.

The benchmark uses [14 practice questions](evaluation/practice.json) against the same 40 paragraphs in five fictional notes. Each method receives the full question unchanged. The answer key specifies the exact paragraph IDs required for each question. Three questions deliberately have no supporting evidence.

| Metric | Keyword search | Literal phrase search |
| --- | ---: | ---: |
| Complete evidence in the top 3, all answerable questions | 7/11 (63.6%) | 0/11 (0%) |
| Direct lookups | 4/4 (100%) | 0/4 (0%) |
| Paraphrases | 1/5 (20%) | 0/5 (0%) |
| Two-passage questions | 2/2 (100%) | 0/2 (0%) |
| False positive rate on unanswerable questions | 2/3 (66.7%) | 0/3 (0%) |
| Identical results after rebuilding the index | 14/14 (100%) | 14/14 (100%) |

### How to interpret the metrics

- **Complete evidence rate at 3** counts an answerable question as a hit only if every required paragraph ID appears in the first three results. For a two-passage question, finding one source counts as a miss. The first row combines the next three groups.
- **False positive rate** divides the number of unanswerable questions that returned at least one passage by the number of unanswerable questions. Lower is better. A question about late fees returned the microphone return rule, which gives a deadline but says nothing about fees.
- **Repeatability** compares ordered passages, source details and scores across two independent index builds. Repeating the same mistake still counts as consistent.

Literal search returned nothing for all 14 questions because none occurred verbatim in a heading or passage. This explains both its zero false positives and its zero evidence hits. Keyword search handled exact vocabulary well but missed “rented mics” when the note said “borrowed microphones”.

These results describe a small practice set with some shared evidence. The [30-question final run](docs/v2-release.md) is reported separately. Neither set measures performance on personal books. PDF and Word support is tested separately. See the [worked examples](baseline/README.md) and [ranked passages and scores](baseline/practice-results.json).

## Verify locally

Tests use local fixtures for Ollama. Real inference tests for optional search models can skip if their weights are missing. Statement coverage cannot tell you whether a passage answers a question. Use the [retrieval evaluation](#retrieval-evaluation) for that.

Run these from the project root with the development dependencies installed.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip check
$files = (Get-ChildItem -File *.py).Name
$modules = Get-ChildItem -File *.py | ForEach-Object {"--cov=$($_.BaseName)"}
& $python -m compileall -q @files tests
& $python -m ruff check @files tests
& $python -m ruff format --check @files tests
& $python -m ruff check --select S @files
& $python -m pytest -q -rs tests @modules --cov-report=term-missing --cov-fail-under=80
& $python evaluate.py
& $python -B compare.py
```

The last two commands print fresh JSON without modifying the snapshots. The first reproduces the original practice results. The second compares Keywords and BM25 on practice and validation. With both models installed, use `& $python -B compare.py --method all` to include Embeddings, Combined and Reranked. To test just one, use `--method embeddings`, `--method combined` or `--method reranked`. See the [verification guide](docs/verification.md) for test coverage and limitations.

For the underlying Streamlit behavior, see the official [basic concepts](https://docs.streamlit.io/get-started/fundamentals/main-concepts), [text input](https://docs.streamlit.io/develop/api-reference/widgets/st.text_input) and [configuration reference](https://docs.streamlit.io/develop/api-reference/configuration/config.toml).
