# Can rewriting help a search?

Under the existing search controls choose **Disabled**, **Rewrite query** or **Search original and rewritten**. Disabled sends nothing to Ollama during search. Both other choices ask local Qwen for one search question. The original remains visible and is always used for drafting, context and verification. Expand the new query to check the wording. An unchanged query or failure runs a single original search. The API also accepts an installed Llama 3.2 model and a timeout.

Only the question enters the rewrite prompt. The [structured output](https://docs.ollama.com/capabilities/structured-outputs) is limited to 96 generated tokens, a 500-character question and a 15-second default socket timeout. Seed 42, temperature zero, four threads and CPU generation reduce variation. The validator compares numbers, dates, codes, many units, capitalized terms, quoted strings, negations and common constraints in order. It rejects malformed, multi-line, answered or directive-like outputs where detectable. These English heuristics can miss a change in meaning or reject a useful paraphrase. Lowercase names, complex conditions and ambiguous terms need particular care.

Rewrite runs the selected method on the accepted question. Both runs the same method separately for each query, with the same filename and collection. It fuses up to 20 ranks per list using the existing reciprocal rank rule with k = 60. Reranked scores each query's own shortlist before the second fusion. A query returned unchanged or rejected keeps original scores and costs only one search.

## Experiment

With both CPU models installed and Ollama running, choose an unused run name.

```powershell
.\.venv\Scripts\python.exe evaluate_rewriting.py --run local1
```

Append `--methods keyword bm25` for a lightweight run. Each case supplies one local rewrite, reused across all methods and both experimental modes. No reference facts are supplied. The per-mode total adds that same measured rewrite duration to each experimental retrieval. Original has zero rewrite cost. Excludes index building, UI and answer drafting. First model calls may be cold. The [practice](../benchmarks/v2/query-rewriting/qwen-cpu/practice.json) and [validation](../benchmarks/v2/query-rewriting/qwen-cpu/validation.json) reports contain every ranking, including improvements, losses and group results.

| Method | Practice original / rewrite / both, out of 11 | Validation original / rewrite / both, out of 30 |
|---|---|---|
| Keywords | 7 / 8 / 8 | 17 / 17 / 17 |
| BM25 | 8 / 9 / 9 | 20 / 20 / 20 |
| Embeddings | 11 / 11 / 11 | 29 / 29 / 29 |
| Combined | 9 / 10 / 10 | 25 / 25 / 25 |
| Reranked | 10 / 10 / 10 | 28 / 28 / 28 |

Practice accepted two changes, repeated ten questions and rejected two outputs. P05 gained complete evidence in Keywords, BM25 and Combined when the model expanded “mics” to “microphones”. Validation applied 14 changes, repeated 17 and rejected 11. All methods returned results for 12/12 absent facts. Neither gains nor losses in complete evidence occurred on validation. The extra median 385 ms (p95 569 ms) gives no reason to enable rewriting by default.

**Meaning still needs review.** V08 drops “stack” from “planet stack filename”. V26 introduces “square units” in a question about distance. These are warning signs even when the required passage stays in the top three. In a copy of the queries array, compare original and query for each applied change. Mark meaning_preserved true only if the target, requested attribute, scope, numbers and constraints all remain equivalent. Mark false for a change and null for uncertainty. Report true, false and unresolved counts separately. The stored true values for unchanged or fallback rows mean byte-identical search text. No semantic grades are claimed for applied changes.

**Synthetic loss, outside both splits.** The regression test `test_synthetic_rewrite_can_lose_evidence` replays the actual P05 wording against a new collection. A deadline uses “rented mics” and three distractors use “microphones” and “returned”. Original ranks the deadline first. Rewriting pushes it below all three distractors. Both retains it. This constructed example demonstrates a risk and contributes no benchmark points.
