# How Folio finds a passage

For the 2.0 architecture, see the [release guide](v2-handoff.md). The [final evaluation](v2-release.md) shows why it helps to check the passages even when Folio declines to answer. Start with the original search below. The extra controls are optional.

Imagine you volunteer at a radio station. You borrowed a microphone. You remember reading a return deadline, but you have five files and no idea which one mentions it.

**Folio is a search box for those files.** Type a question and it brings back the paragraphs most likely to help. You can read the original words and see where they came from. Everything runs on your computer.

![The question and the index meet at the scoring step. Return, borrowed and microphones each add one point. The highest-ranked note gives the deadline. If every score is zero, the app displays no results.](how-folio-works.png)

## Follow one question in Keywords mode

> When should I return borrowed microphones?

1. **Read the notes.** Python opens five fictional files. Headings and blank lines separate the text into 40 paragraphs. Each gets an address. For example, `field.md:007` means the seventh paragraph in [field.md](../notes/field.md#microphone-returns).
2. **Make a word index.** Think of the index at the back of a textbook. You look up a word and see which pages contain it. Here the entry for `microphones` points to `field.md:007`. Programmers call this an *inverted index* because you start from a word to find the text containing it.
3. **Look up the question words.** Folio converts the words to lowercase. For each different word it finds, Python adds one point to every matching paragraph. A heading counts too. Repeating a word adds nothing.
4. **Rank the passages.** The return rule scores **3** for “return”, “borrowed” and “microphones”. The weather rule scores **1** because it says “when rain starts”. Only these two passages match, so Folio shows two. The limit is three. Ties go in paragraph ID order.
5. **Read the evidence.** The top result comes from **Microphone returns**. Here is the full paragraph.

> Return borrowed microphones to the blue locker by noon on Monday. Coil each cable loosely before packing it.

Now you know the deadline is **noon on Monday**. You found it by reading the source. The score tells you how many different words matched. A score of 3 says nothing about how certain the answer is.

## Which search method should I choose?

- **Keywords** gives one point per distinct matching word. Try this when you remember some of the wording.
- **BM25** gives uncommon words more weight. Try “Where can I park my bike?” in the demo. The Bike parking section rises to first place because “bike” is a useful clue.
- **Embeddings** compares the meaning of the question with each paragraph. After [local setup](../README.md#optional-offline-embeddings), try “When must rented mics come back?” MiniLM finds the microphone return rule despite the different wording.
- **Combined** gives points for a passage's position in each search. A passage ranked highly by both can beat a passage ranked first by only one. [See when that helps and when it hurts](../benchmarks/combined.md).
- **Reranked** reads your question together with each of the 20 best Combined passages, then shows the three highest scores. If a result says **Combined #8**, it started in eighth place. [Compare the extra time and results](../benchmarks/reranked.md).
- **Literal phrase** looks for an exact sequence of characters, ignoring case. Try `borrowed microphones` when you remember the phrase.

Folio displays the original text. Always read the passage before using it. Two common pitfalls are worth checking in the demo.

| Question | What happens |
| --- | --- |
| When must rented mics come back? | Keywords and BM25 miss the rule. Embeddings ranks it first. |
| How much is the late fee for borrowed microphones? | The return rule ranks first, even though the notes say nothing about a fee. A keyword match can mislead you. |

## How to compare the results

A question can require two separate passages. The [benchmark](../benchmarks/bm25.md) counts a complete hit only when every required passage appears in the first three results. It also tracks whether Folio returns a passage when the notes contain no answer.

On the fictional astronomy collection, Keywords found complete evidence for 17 of 30 answerable questions, BM25 for 20 and Embeddings for 29. All three returned results for all 12 missing facts. Compare [the validation answer sheet](../evaluation/validation/answer-sheet.md) with [the measured results](../benchmarks/embeddings.md).

## Which files matter?

For a book, select **My notes**. With multiple documents, **Search in** lets you pick one book before ranking the results. The PDF page number counts from the first page of the file.

| File | What it does |
| --- | --- |
| [app.py](../app.py) | Builds the Streamlit page, reads the question and displays highlighted passages. |
| [api.py](../api.py) | Accepts local JSON requests and reports availability and timings. |
| [service.py](../service.py) | Shares document loading, index selection and scoped search between the UI and API. |
| [rewriting.py](../rewriting.py) | Validates an optional local paraphrase and can combine two rankings. |
| [pipeline.py](../pipeline.py) | Prepares evidence, drafts answers and applies the same refusal rules in all clients. |
| [rag_eval.py](../rag_eval.py) | Compares retrieved and oracle evidence. Keeps reviewer decisions separate from automatic checks. |
| [profiling.py](../profiling.py) | Times individual stages and counts events without recording questions. |
| [retrieval.py](../retrieval.py) | Opens files with `pathlib`, splits paragraphs, builds the index and counts points with `Counter`. |
| [document_readers.py](../document_readers.py) | Turns PDF pages and Word paragraphs or table rows into searchable passages. It keeps page numbers for PDFs. |
| [bm25.py](../bm25.py) | Builds an in-memory SQLite index and ranks paragraphs using BM25. |
| [embeddings.py](../embeddings.py) | Encodes passages with local MiniLM and ranks them using NumPy cosine similarity. |
| [combined.py](../combined.py) | Combines the two ranked lists and keeps each passage's original positions. |
| [rerank.py](../rerank.py) | Uses a second local model to judge each question and candidate together. |
| [answers.py](../answers.py) | Asks a small local model for short answers and connects each sentence number to the original passage. |
| [refusal.py](../refusal.py) | Checks the source, copied answer, topic and some conflicting values before displaying a draft. |
| [protection.py](../protection.py) | Screens common instructions in notes before Qwen sees them. Search still shows the original text. |
| `tests/test_rerank.py` | Checks shortlist boundaries, scores, ties, source scope and offline behavior. |
| [compare.py](../compare.py) | Compares search methods against the practice and validation keys. |
| [evaluate.py](../evaluate.py) | Runs only the practice questions and compares the returned IDs with the answer key. |

| Other files | Purpose |
| --- | --- |
| `notes/archive.md`, `notes/field.md`, `notes/programming.md` | Recording archives, equipment and fieldwork, and radio schedules respectively. |
| `notes/studio.txt`, `notes/volunteers.md` | Studio rules in plain text and volunteer policies in Markdown. |
| `private_notes/.gitkeep` | Empty marker so Git creates your personal notes folder. |
| [Practice questions](../evaluation/practice.json) and [final report](v2-release.md) | Use practice for development. The final evaluation has already run once. |
| `tests/test_retrieval.py`, `tests/test_app.py`, `tests/test_evaluate.py` | Check search rules, page interactions and evaluation calculations respectively. |
| `tests/test_documents.py` | Builds temporary PDF and Word examples to check extraction, source details, errors and filtering. |
| `tests/test_bm25.py`, `tests/test_combined.py`, `tests/test_compare.py` | Check SQLite ranking, combined ranks, file filters and benchmark metrics. |
| `style.css`, `.streamlit/config.toml` | Page design and local server settings respectively. |
| `assets/logo.svg`, `assets/lock.svg`, `assets/file.svg`, `assets/illustration.svg` | Folio logo, privacy symbol, source icon and folder illustration. |
| `requirements.txt`, `requirements-dev.txt`, `requirements-lock.txt` | App dependency, development tools and the exact tested package versions. |
| `.gitignore`, `.gitattributes` | Keep local files out of Git and preserve consistent text and binary formats. |
| `baseline/`, `benchmarks/` | Practice results, method comparisons and individual rankings. |
| `README.md`, `docs/verification.md` | Setup instructions and the record of checks and limitations. |
| `docs/start-here.md`, `docs/how-folio-works.png` | This guide and its diagram. |
