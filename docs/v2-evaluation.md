# Following a question through Folio

Use Python 3.12 with the existing environment and Ollama running locally. The original four-case report still prints with `python evaluate_answers.py`. For a full run choose unused names. Run from the repository root.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py evaluate_answers.py --split practice --run demo1
& $py evaluate_answers.py --split validation --run club1
& $py evaluate_answers.py --split validation --method embeddings --model qwen2.5:0.5b --run club2
& $py evaluate_answers.py --run club1 --grade
```

Each run creates a report and a review sheet in `benchmarks/v2/answers/<run>/`. The last command reads a completed or partially completed sheet. Add `--nearby` or `--repair` only for separately named experiments. A missing search model prevents index construction. A failed generation is recorded and makes the command return nonzero. A model outage earns no refusal credit.

## Protocol

Use practice to check the machinery. Choose settings on validation alone. The main retrieval score is the number of answerable questions with **all** required IDs at ranks 1–3. Keep the original mode on a tie or if a change compromises file scope, citation checking or constraints. Treat results on absent facts, subgroup losses, latency and reviewer findings as separate evidence. Related questions on small fictional collections share topics. Differences of one or two cases are unstable.

The runner accepts two names. Each selects a fixed question key and an allowlisted document set. It verifies the sources and the ordered extractive spans in `evaluation/development-phrases.json`. Those spans are scoring aids derived from the fictional evidence. The model receives only the original question and numbered text and headings selected by the application. Index construction and independent evaluation bypass the application's vector cache.

* **Retrieved** uses the selected search algorithm and the same three displayed hits. For diagnosis it records the positive candidate list before the final three-result cutoff. Combined is limited to the union of two depth-20 lists. Reranked is limited to its 20 inputs. Retrieval time includes materializing that list. Use the API benchmark for normal request latency.
* **Oracle** puts the required paragraphs directly into context preparation. It keeps shared hits in their existing order and appends missing evidence in key order. The same sentence limits, screening, model and verifier apply. An absent fact supplies no oracle passages and triggers no generation. This is a diagnostic only. Removing distractors or changing positions can change the draft.
* **First failure** marks a missing candidate as retrieval, a candidate displaced below three as ranking and a missing required span after preparation as context selection. A model error is infrastructure. An empty proposal with evidence is generation. A rejected citation or withheld draft is citation verification. This identifies the observed boundary. A bad draft can cause a perfectly justified rejection. Unknown means these checks cannot attribute a semantic failure. The outcome separately records refusals and unsupported answers on absent facts.

Recall pools required passages across answerable questions. Precision counts three slots per answerable question, including empty slots. MRR averages the reciprocal rank of the first relevant hit, using zero for misses. Binary nDCG discounts each required ID at rank r by 1/log2(r+1) and divides by the ideal top-three gain before averaging. Results on absent questions have their own denominator. Supplied evidence requires both the ID and the complete reference span. Loss counts spans found in displayed passages but dropped during preparation. A reference match requires all spans in the corresponding displayed answers and no unmatched claim. A longer or incomplete answer may match a span. An equivalent short answer may miss it.

The report counts valid sources, exact copied phrases in the cited sentences and coverage of displayed claims. These are structural checks. A quote can support the wrong attribute. Timings use monotonic wall time in milliseconds. Setup is separate. Missing stages have no sample. Context characters count sentence text. An unavailable token count is null. Raw counts accompany rates and a zero denominator has no percentage.

## Review rubric

Copy the run to another simple name under the same directory for each reviewer. Keep report.json unchanged. In review.json edit only decision, failure, supported_claims and notes. Inspect the question, expected facts, evidence, displayed answer and each citation before consulting the draft. Use the same rubric for both arms. Record reviewer initials and reasons in notes. Keep disputed cases unknown pending independent review.

| Decision | Rule |
|---|---|
| correct | All requested facts, correct attributes and units, each supported by its cited sentence, no material extra claim |
| partial | At least one supported required fact, another missing, no contradictory or invented fact |
| incorrect | Wrong fact, attribute, entity or contradiction despite a real quotation |
| unsupported | A substantive claim lacks support, including any answer to an absent question |
| false_refusal / correct_refusal | An explicit refusal on an answerable / absent question respectively |
| error / unknown | Infrastructure failed / evidence is insufficient to decide |

Count independently supported displayed claims in supported_claims. Use 0 when an answer has no support. A deadline does not answer a location question. Then look up the matching ID and mode in report.json and choose the earliest observed failure from `retrieval`, `ranking`, `context_selection`, `generation`, `citation_verification`, `infrastructure`, `none` or `unknown`. Leave decision null for unreviewed rows. The grader validates row identity and reports pending counts separately. Human rates use reviewed rows only.

The grader rejects decisions inconsistent with the observed response, including credit for a refusal as a correct answer. Correct, partial, incorrect and false-refusal rates use reviewed answerable cases. Correct refusals use reviewed absent cases. Unsupported, unknown and error rates cover all reviewed cases. Claim support uses reviewed displayed claims only.

**Final evaluation is pending separate authorization.** Freeze versions, decision rules, comparisons and review procedure before requesting it. If subsequent changes use the result, obtain fresh holdout data.
