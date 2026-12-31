# Verify Folio locally

Run the [verification commands](#verify-locally) from the repository root with the development dependencies installed. The test suite uses fictional data and creates temporary PDF and Word files. It does not require personal notes.

## Automated checks

The [2.0 release record](v2-handoff.md) links each experiment and its limitations. The [commands below](#verify-locally) cover every root Python module, retaining the 80% statement coverage gate.

| Test file | What it checks |
| --- | --- |
| [test_pipeline_eval.py](../tests/test_pipeline_eval.py) | Retrieved versus oracle evidence, stage attribution, missed spans, timeouts and manual review |
| [test_rewriting.py](../tests/test_rewriting.py) | Protected terms, invalid responses, scope, original question visibility and improvements and losses |
| [test_backend.py](../tests/test_backend.py) | Six UI/API result comparisons, citations, redacted errors, concurrency and document changes |
| [test_performance.py](../tests/test_performance.py) | Timing and queue accounting, safe metrics, bounded workload, temporary data isolation and reuse |
| [test_release.py](../tests/test_release.py) | Grade consistency, replay without inference, exclusive report creation, Docker imports, dataset and CI boundaries |
| [test_release_runner.py](../tests/test_release_runner.py) | Approval checks, freeze mismatches, repeat protection, practice requests and offline grading without access to the final key |
| [test_retrieval.py](../tests/test_retrieval.py) | Paragraph boundaries, heading inheritance, file selection, distinct words, ties and literal matches |
| [test_bm25.py](../tests/test_bm25.py) | Ranking, code-like queries, accented words, SQLite operators, empty results and file scope |
| [test_combined.py](../tests/test_combined.py) | Rank arithmetic, tie order, shortlist depth, file scope and results found by only one method |
| [test_rerank.py](../tests/test_rerank.py) | Combined shortlist, pair scoring, ties, missing model behavior, UI and optional offline CPU inference |
| [test_refusal.py](../tests/test_refusal.py) | Quote and document checks, topic words, policy codes, conflicting numbers and the refusal message |
| [test_protection.py](../tests/test_protection.py) | Mixed facts and model instructions, quoted study rules, heading screening and display of original citations |
| [test_answers.py](../tests/test_answers.py) | Local-only requests, invalid replies, source binding, opt-in behavior and service outages |
| [test_embeddings.py](../tests/test_embeddings.py) | Stable cosine ranks, file scope, cache reuse and recovery, model changes, missing models and optional CPU inference with network connections blocked |
| [test_documents.py](../tests/test_documents.py) | PDF pages and bookmarks, same-page context in all four search modes, Word headings and tables, skipped files, session caching and collection isolation |
| [test_app.py](../tests/test_app.py) | Switching methods, private file updates, escaped text, missing FTS5 support and empty collections |
| [test_evaluate.py](../tests/test_evaluate.py) | Complete evidence, false positives, practice isolation and baseline reproduction |
| [test_compare.py](../tests/test_compare.py) | Citation checks, reciprocal rank, repeatability, latency calculations and dataset selection |

## Quick manual check

1. Open **Harborlight Radio** and select **Keywords**. Search for “When should I return borrowed microphones?” Check that the first result is `field.md:007` with a score of 3.
2. Switch to **Literal phrase**. The full question should return no matches. Search for “borrowed microphones” to find the rule.
3. Switch to **BM25** and search for “Where can I park my bike?” The first passage should mention the silver rail in the courtyard.
4. For a PDF with selectable text, choose **My notes** and try a phrase you know. Check the filename and physical page. Open the context under a result and compare the adjacent paragraphs with that page. Check the same results and scores remain when you collapse it. Switch back to the fictional collection and confirm that the PDF is absent.
5. With MiniLM installed, switch to **Embeddings** in the demo and try “When must rented mics come back?” Check that the first result is the original Monday return rule. See the [three-method comparison](../benchmarks/embeddings.md).

## Interpreting a run

Compare the ordered IDs and scores with the [saved practice report](../baseline/practice-results.json) and the [BM25 results](../benchmarks/bm25-results.json). Timing varies by machine. The [benchmark report](../benchmarks/bm25.md) explains the measurement procedure and shows examples of retrieval failures.

Test coverage measures which statements ran. It cannot establish that a result answers the question. Both word-based methods can miss synonyms and return plausible passages for facts the notes do not contain.

## Local file safety

Keep personal notes in `private_notes/`. The published examples use fictional data. Keep local release runs and grading worksheets out of Git. Only the [aggregate final results](../benchmarks/v2/final-summary.json) belong in the release alongside the [report](v2-release.md). Use trusted documents, keep the server bound to loopback and review dependency advisories for your installed versions. Folio skips protected or unreadable PDFs and limits the unpacked size of Word documents. These checks do not guarantee that an arbitrary file is safe to parse.

## Verify locally

Tests use local fixtures for Ollama. Real inference tests for optional search models can skip if their weights are missing. Statement coverage cannot tell you whether a passage answers a question. Use the [retrieval evaluation](search.md#retrieval-evaluation) for that.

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

The last two commands print fresh JSON without modifying the snapshots. The first reproduces the original practice results. The second compares Keywords and BM25 on practice and validation. With both models installed, use `& $python -B compare.py --method all` to include Embeddings, Combined and Reranked. To test just one, use `--method embeddings`, `--method combined` or `--method reranked`. See [automated checks](#automated-checks) for test coverage.

## Four-question practice diagnostic

The [final evaluation](v2-release.md) used normal search once per question. Separately, the [112 development evaluations](../benchmarks/v2/answers/review.md) covered 14 practice and 42 validation questions in two modes. See the [development protocol and frozen grading rubric](v2-evaluation.md). Its authorization note records the state before the final run. The four-case diagnostic below uses practice data only.

Run `python evaluate_answers.py` with the local Qwen model installed and Ollama running. Use `--model llama3.2` to evaluate the other supported answer model. The command prints JSON for four fictional practice questions. For each question it runs the default drafting and verification steps twice, first with Keyword search results and then with only the passages named in the practice key. The known-evidence run preserves the rank order of shared passages.

For the two-part microphone question, a complete answer needs both **Friday at midnight** from `archive.md:007` and **blue locker** from `field.md:007`. The report records the ranked passages, numbered sentences supplied to the model, proposed claims, copied-quote checks, and claims displayed after verification. A copied deadline can pass citation checks and still miss the requested location. The scorer checks these specific extractive phrases and their source IDs. It is a diagnostic for these cases, not a general judge of answer quality.

The controls ask about the microphone deadline, the backup schedule, and a microphone late fee absent from the demo. For an absent fact, the known-evidence run supplies no sentences and skips the model. A service error is recorded separately and gives the command a nonzero exit code. Timings separate setup, keyword lookup and drafting. The first answer request can include model startup.

One paired run used Qwen `qwen2.5:0.5b` (model ID `a8b0c5157701`) with Ollama 0.40.26 on CPU. These four practice cases diagnose behavior and are too few to estimate general answer accuracy. [Recorded inputs, drafts, citations, and outcomes](../benchmarks/practice-answers-qwen.json)

| Practice question | Keyword results | Known evidence only |
|---|---|---|
| P11 · Backup time and microphone return location | False refusal | False refusal |
| P03 · Backup time | Correct answer | Correct answer |
| P01 · Microphone return deadline | False refusal | False refusal |
| P12 · Microphone late fee | Correct refusal | Correct refusal (empty input) |

On P11, Keywords ranked the microphone rule first and the backup rule second. Both runs sent the same numbered sentences. Qwen cited the microphone sentence for its backup-time claim and gave a drive-handling instruction as its other answer. Verification withheld the draft. On P12, Qwen proposed a $20 fee in the retrieved run, and verification withheld that unsupported claim.

GitHub Actions runs the Windows/Python 3.12 locked base environment, lint, formatting, and the test suite on pushes and pull requests. Tests compare the practice report with the frozen baseline and exercise the paired answer evaluation with deterministic local fixtures. Optional real search-model tests report skips when their weights are absent. Live Ollama evaluation runs locally.
