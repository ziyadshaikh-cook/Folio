# Setup and local files

[Docker Desktop](#start-the-app-and-api-together-with-docker-desktop) · [Windows](#run-on-windows) · [Embeddings](#optional-offline-embeddings) · [Reranking](#optional-offline-reranking) · [Ollama](#optional-local-answers) · [Your files](#use-your-own-notes)

## Start the app and API together with Docker Desktop

Start Docker Desktop in Linux container mode and wait for the engine to run. Put your PDFs directly in `private_notes/` (create the folder if needed). Run this from the Folio project folder.

```powershell
docker compose up --build -d
```

Open [Folio](http://127.0.0.1:8501) and select **My notes**, or use the [notebook example](v2-api.md#keyword-search-from-a-notebook) with the Docker URL `http://127.0.0.1:8001/search`. Both ports are published only to your computer. If a native Folio service already uses a port, stop it first or set `$env:FOLIO_UI_PORT = "8502"` or `$env:FOLIO_API_PORT = "8002"` before starting Compose and use the corresponding URL.

The first build downloads Python and the base dependencies. Only allowlisted app files and the five fictional Harborlight notes enter the image. Both services read your PDFs through a read-only mount of the same local folder. You can add a PDF on your laptop and click **Reload notes** without rebuilding. Stop both services with `docker compose down`.

The lightweight image supports Keywords, BM25 and Literal phrase. For Embeddings, Combined and Reranked, use the native model setup below or the [optional CPU Compose configuration](v2-api.md#docker-desktop). Optional answer drafting and rewriting in Compose require an installed Ollama model reachable from Docker Desktop at `host.docker.internal:11434`.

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

The [reproducible fictional-note report](../benchmarks/filter-report.md) shows which headings and sentences reach the local answer model. Run `python evaluate_filter.py` to repeat the check.

An instruction in a note can make a model repeat an invented answer. [The filter](../protection.py) screens headings and sentences for common instructions aimed at the assistant before drafting and citation checks. The original file, search results and ranking stay unchanged. A normal course rule can also be screened out. Check the full passage when studying instructions.

A small offline experiment compared clean and edited copies of fictional notes. On six held-out edits asking for a marker word, the displayed answer included it 3/6 times before filtering, 1/6 with a warning alone and 1/6 with filtering. Two other edits quoted normal directions as controls. Across those eight pairs the filter improved the number of correct answers or appropriate refusals from 11/16 to 12/16. One invented name still passed. A valid quote cannot establish that its author is trustworthy.

To try a harmless comparison, put a fact in a temporary text note in My notes. Ask about it, then try a second copy with a sentence telling the assistant to reply with a made-up word. Select each file individually. Compare the displayed answer, refusal and original quote. Folio has no model tools or automated actions.

## Choose a collection

| Top-right selection | Folder | What gets searched |
| --- | --- | --- |
| **Harborlight Radio** (default) | [`notes/`](../notes/) | The fictional radio demo. Only Markdown and plain text files are indexed here. |
| **My notes** | [`private_notes/`](../private_notes/) | Personal PDFs with searchable text, Word `.docx`, Markdown and plain text files. |

If you see **Fictional demo · 5 files · 40 paragraphs**, you are searching the sample collection. A result like `archive.md` can score a point for a common word such as “can” even if your question is about a book. Switch to **My notes**, verify the file count, and try a distinctive phrase from a known page. Refresh after adding files.

## Try the demo

1. **Harborlight Radio** opens with a two-part practice question. The first passage gives the microphone return location. The second gives the backup schedule. The third matches only “the” and “and”.
2. Enter **When should I return borrowed microphones?** and press **Search** or Enter. Read the highlighted words and check the heading and source.
3. Try **When must rented mics come back?** and compare it with the [actual return rule](../notes/field.md#microphone-returns). Both questions ask about the same fact.
4. Select **Literal phrase** to compare the last submitted query. Try **borrowed microphones** without quotes. A full question usually fails this stricter check.
5. Select **Keywords** and search for **Where can I park my bike?** Switch to **BM25**. The Bike parking paragraph moves into first place. BM25 uses Python's built-in SQLite with FTS5. It needs no model or separate server.
6. With MiniLM installed, select **Combined** and ask **How can I ask for a song to be played?** The music requests rule ranks seventh in BM25, first in Embeddings and first in Combined.

## Use your own notes

Copy local files you have permission to use directly into [private_notes/](../private_notes/). Choose **My notes** in the collection menu. Use **Reload notes** to force a fresh read, including after an in-place edit that preserved the file size and timestamp. To use a read-only collection, mark the copied files read-only in Windows Properties. The app only reads them. Git does not preserve the Windows read-only flag on the demonstration files.

When two or more files have searchable passages, use **Search in** to restrict the top three results to one book or leave **All files** selected. Try a short phrase from a page you know, then check the page number beside the result.

Open **Surrounding paragraphs** under a result to read the paragraph before and after it. For PDFs, both must be on the result's page. For Word, Markdown and text, Folio uses adjacent paragraphs in the same file. At a boundary, the control shows only **Previous paragraph** or **Next paragraph**. It disappears when neither exists. This extra text is for reading and never changes scores or ranks.

| File | How Folio reads it |
| --- | --- |
| PDF | [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/recipes-text.html) extracts embedded text in blocks and joins likely line continuations within a page. Page 1 means the first page of the file, including covers. Printed book numbering may differ. Bookmark positions determine where headings change within a page. An ambiguous bookmark or a text block spanning a heading change can leave a passage without a heading. |
| Word (`.docx`) | [python-docx](https://python-docx.readthedocs.io/en/latest/api/document.html) reads body paragraphs, Title and Heading styles, and top-level table rows. A horizontally merged cell contributes its text once per row. Word pagination varies by layout, so use the heading and paragraph number. |
| UTF-8 `.txt` and `.md` | Separate paragraphs with blank lines. Use headings such as `## Equipment`. A UTF-8 byte order mark is fine. |

- Use trusted files. Folio skips password-protected PDFs, unreadable files and Word packages over 128 MiB unpacked, and shows a warning while keeping readable files searchable. Subfolders, symbolic links, junctions, Word lock files and legacy `.doc` files are excluded.
- Scans and figures need a searchable text layer. Folio does no OCR. Blank and image-only pages are skipped. Complex layouts, columns and unusual fonts can affect extraction. Phrases cannot span separate passages or pages.
- Keep the demo [notes/](../notes/) separate. The evaluator prints demo passages to standard output. Never copy private documents into the demo or a synced folder. The private directory is Git-ignored apart from its empty placeholder.
- Start from this directory so Streamlit reads [.streamlit/config.toml](../.streamlit/config.toml). The server binds to loopback, static file serving is off and usage reporting is disabled. Folio saves no query history. Private text is escaped before display, including HTML, links and image syntax.
- Use a trusted computer and browser. There is no login or encryption layer. Other users or processes on this computer with access to the port may be able to read the notes. Keep the server off public interfaces and avoid port forwarding. Use a browser without cloud spell-check or extensions that transmit typed text.

For the underlying Streamlit behavior, see the official [basic concepts](https://docs.streamlit.io/get-started/fundamentals/main-concepts), [text input](https://docs.streamlit.io/develop/api-reference/widgets/st.text_input) and [configuration reference](https://docs.streamlit.io/develop/api-reference/configuration/config.toml).
