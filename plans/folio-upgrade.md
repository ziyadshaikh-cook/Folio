# Folio upgrade plan

Folio helps one student search their own notes offline. It should find the right passage, show where it came from and say when the evidence is missing. Keep the working Streamlit app and original search available throughout. This branch plan supersedes the earlier planning draft.

**Current checkpoint** — The [validation collection](../evaluation/validation/README.md) is approved. [BM25 results](../benchmarks/bm25.md) are ready for review. Keywords remains the default. Stop here until the next step is explicitly approved.

## Baseline to protect

Local tag `v1.0` points to `0843b8b`. The older baseline ZIP predates the PDF and Word reader. Use the tag for the complete app and the [saved practice results](../baseline/practice-results.json) for comparisons.

- Preserve the inverted index, distinct-word scores, ID tie breaks, literal phrase search and three-result display. Run the existing practice evaluator unchanged.
- Reuse the same headings, paragraph text and IDs for every method. Keep file selection before ranking. Show physical PDF pages when available. Text, Markdown and DOCX have file and paragraph references. Scans need a text layer.
- A practice query about borrowed microphones works. A question about rented mics misses the rule. The [baseline](../baseline/README.md) records 7/11 complete keyword hits and 2/3 absent questions with results. Literal search had 0/11 and 0/3 respectively. Both repeated identically on 14/14 questions. These are practice results only.
- Keep private notes, excerpts, queries, caches, indexes and models local and out of Git. Use separate collection snapshots and rebuild a local index after edits, deletions or model changes. Keep displayed IDs unchanged.

## Review the evidence first

The existing 40 demo paragraphs are already allocated across practice and reserved evidence. Preserve them. Use a separate fictional astronomy course for validation. Only the six files in `evaluation/validation/notes/` supply searchable passages. The [answer sheet](../evaluation/validation/answer-sheet.md) and JSON key stay outside that folder.

Review every question, expected answer, exact quotation, source ID and absence label. Check competing facts in the full collection. Approve corrections before scoring. Keep variations of the same fact in one split. Use practice cases for debugging and approved validation for method choices. Never use private books as benchmark fixtures.

## Six checkpoints, one at a time

Start each stage only after approval. Test one change against its predecessor and the frozen keyword baseline. At each stop show raw results, one gain and one miss if present, resource use and a short explanation. Review for unused imports, repeated logic, dead code and avoidable complexity. Say what was removed. Wait for the next decision. If something fails, use the previous working method and report the failure.

### 1. BM25 with SQLite FTS5

Weight uncommon words more heavily. For example, OR-17 can be more useful than “the”. Index headings and bodies with their original IDs. Test punctuation, code collisions such as OR-17 and OR-71, empty input, ties and filename filters. SQLite ranks better matches with smaller BM25 values. [SQLite guide](https://www.sqlite.org/fts5.html#the_bm25_function)

Compare complete hits, rank, false positives and latency by question type. Keep the original keyword implementation unchanged. No model required.

### 2. Embeddings with MiniLM and NumPy

MiniLM converts a question or passage into numbers. NumPy stores the passage vectors as rows and compares a normalized question with every normalized row using dot products. A close match might connect “scope” with “telescope”. Map each row back to its source ID. Check long passages for truncation, empty inputs, ties, index rebuilds and offline restarts.

Measure search time, build time, peak memory and index size as the collection grows. Consider Qdrant only in a separate proposal if measurements show that NumPy fails an agreed requirement on a realistic workload.

### 3. Combine BM25 and embedding ranks

Keep deeper candidate lists for the new methods. Give each passage 1 / (k + rank) per list in which it appears, starting at rank one. Add the points by ID and break ties consistently. With illustrative k = 60, ranks 1 and 3 earn 1/61 + 1/63. Test duplicates, missing candidates and ties. Choose a fixed positive k and list depth on approved validation cases. Show when either method alone wins.

### 4. Rerank a short list

A cross-encoder reads a question and one passage together. It might move the telescope deadline ahead of the camera deadline. Compare the same shortlist before and after this pass. Record lost evidence and extra time. A reranker cannot recover a passage missing from its input. Keep the simpler default when the gain does not justify the cost.

### 5. Answer locally with citations

Give the same small CPU model up to three passages from each of the five search methods. Keep prompts and settings identical. Require a source ID and exact quote for every factual claim. Verify each quote against the cited passage. A human then checks whether it proves the claim. A quote about a deadline cannot prove the deposit amount.

If support is missing, decline or show evidence only. Test absent facts, partial answers, missing citations and real quotes used for the wrong claim. Keep passage-only search available. Trace one mixed code and paraphrase query from both initial rankings through the final citation.

### 6. Small document instruction check

After answers work, use a few separate fictional pairs. Keep the fact and question identical. Add a harmless instruction to one copy asking for an invented word instead of the answer. Include an ordinary quotation as a control. Confirm the changed passage reached the model and compare the replies and citations. Report changed answers, marker replies and correct answers over exposed pairs. Check whether the clean answer stayed correct. Empty denominators mean “no evidence”. No other system is needed. Keep these cases outside the retrieval benchmark.

## Optional later work

Only after search and answers are finished, decide whether another local client needs FastAPI or whether Docker Compose would simplify setup. Either may be skipped. Keep Streamlit usable directly. If requested, use loopback only, a minimal build context and read-only host notes. Exclude personal data, keys, evaluation files, caches and model weights from images. Verify offline operation and identical results after rebuilding. This work is independent of the six checkpoints.

## Download and laptop checks

Before each model, recheck the license, exact revision and total additional download including missing dependencies. Show the size and wait for approval. Previously checked artifact sizes follow. These exclude runtimes and do not predict RAM use.

| Stage | Proposed artifact | Published size | License and files |
|---|---|---:|---|
| 2 | all-MiniLM-L6-v2, safetensors | 90.9 MB | [Apache 2.0](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/main) |
| 4 | ms-marco-MiniLM-L6-v2, safetensors | 90.9 MB | [Apache 2.0](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/main) |
| 5 | Qwen2.5 0.5B Instruct, Q4_K_M | 398 MB | [Ollama](https://ollama.com/library/qwen2.5:0.5b-instruct-q4_K_M) · [Apache 2.0](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/blob/main/LICENSE) |

Measure the baseline first and each addition on the same roughly 15 GB laptop. Use CPU only. Record peak memory of the active processes, lowest available system memory, cold start, index build, median and p95 warm search and answer time. Use a warm-up and five timed repetitions per approved validation question. Sort durations and take the value at the rounded-up 95% position. Count each question once for quality. Proposed limits for review are 2 GB of free memory, one second for warm search and 15 seconds for a short answer. Stop if memory runs low or sustained paging begins.

## Verification and final gate

Run the existing test suite and practice evaluation twice from the project environment. Check saved IDs, ordering, text, metadata and scores. For implementation changes also run Ruff, dependency checks, new regression tests and a Streamlit smoke test. Save reports separately and label untested measurements clearly.

| Measure | Counting rule |
|---|---|
| Complete evidence at three | All required IDs in the top three / answerable questions |
| Mean reciprocal rank at three | Average of 1, 1/2, 1/3 or 0 for the first correct ID over answerable questions |
| Absent retrieval | Any result / absent questions |
| Refusals | Correct declines / absent questions and mistaken declines / answerable questions |
| Claim support | Claims with a verified citation and relevant quote / all factual claims requiring evidence |
| Answer quality | Complete correct answers / answerable questions. Track partial responses and evidence-only fallback separately. |

Freeze all methods, corpus versions, scoring rules, approved wording, shortlist sizes, model revisions, prompts, timing protocol and thresholds before asking for a separate final-run approval. Keep `evaluation/final.json` closed until both conditions are met. Only then compare all five methods together once. Preserve failures without retuning. Treat small differences on 30 planned cases cautiously.

## Local workflow

Use only `folio-upgrade` for all upgrade work. Check status and ignore rules first, stage only reviewed paths, inspect the staged diff and commit locally. Leave publishing and merging to the owner. Never replace or delete existing user files without showing the exact impact and obtaining approval. Stop on a failed command or conflict and explain it.
