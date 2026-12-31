# Verify Folio locally

Run the [verification commands](../README.md#verify-locally) from the repository root with the development dependencies installed. The test suite uses fictional data and creates temporary PDF and Word files. It does not require personal notes.

## Automated checks

The [2.0 release record](v2-handoff.md) links each experiment and its limitations. The [README commands](../README.md#verify-locally) cover every root Python module, retaining the 80% statement coverage gate.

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
