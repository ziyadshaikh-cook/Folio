# Folio 2.0 · Final evaluation report

**Folio found all required passages for 22 of 25 answerable questions, but only five received a fully correct answer.** Most missed answers occurred even when the top three search results contained the necessary evidence.

The authorized run completed once on 31 December 2026 at 11:08 UTC. All 30 requests completed without a technical error. The results below come from the saved run and the subsequent review of its seven displayed answers. [Aggregate results in JSON](../benchmarks/v2/final-summary.json) · [Frozen configuration](../evaluation/release-lock.json) · [Development results](../benchmarks/v2/answers/review.md)

## What happened to the 30 questions?

| Evidence in the top three | Full credit | Partial credit | Refused | Total |
|---|---:|---:|---:|---:|
| All required passages found | 5 | 2 | 15 | 22 |
| One or more required passages missing | 0 | 0 | 3 | 3 |
| No answer in the notes | 0 | 0 | 5 | 5 |
| **All questions** | **5** | **2** | **23** | **30** |

**Search.** The primary metric was complete evidence in the first three results. Keywords achieved 22/25 (88%). Across the 25 answerable questions, 27 of 30 required passage references appeared in the first three results (90% recall). Those hits occupied 27 of 75 available slots (36% precision). Mean reciprocal rank was 0.807 and normalized discounted cumulative gain at three was 0.822.

**Answer coverage.** Folio answered 7/25 (28%) and refused 18/25 (72%) answerable questions. Of those 18 refusals, 15 followed complete retrieval. The default context step selects sentences from only the first passage, or the first two for some multipart questions. The saved results cannot isolate whether context selection, drafting or verification caused each refusal.

**Missing information.** Search returned at least one passage for all five questions with no supporting evidence. Folio correctly declined to answer all five. This small sample cannot establish how often it would make an unsupported claim on other documents.

## How the seven answers were graded

One person graded each displayed response against the question and cited evidence. The reviewer gave five full-credit grades (71.4% of seven) and two partial grades (28.6%). All seven responses contained a phrase supported by the cited text. A supported phrase can still miss the question.

The two partial grades involve judgment calls. One answer supplied the requested time exactly. The other named a piece of equipment but omitted both requested details. Under a strict reading of the [rubric](v2-evaluation.md), the first could receive full credit and the second no credit. The table preserves the reviewer's original choices. There was no second independent review.

Across **all 25 answerable questions**, the full-credit rate was **5/25 (20%)** and the partial-credit rate was **2/25 (8%)**. Refusals were classified separately using evidence availability. No partial-credit weighting or combined accuracy score was applied.

## Timing and scope

| Server processing time across all 30 requests | Seconds |
|---|---:|
| Median | 0.757 |
| 95th percentile | 1.513 |
| Maximum | 3.031 |

Timings cover the local API handler, including model calls. Browser rendering and network transit are outside the measurement. The runner used the same five fictional notes as practice. The questions were reserved during development, but the note collection was familiar. These figures describe this run and do not establish performance on new corpora, PDFs or personal notes.

## Frozen configuration

The run used commit `ef615e10842e62636ea06c71d438d11684c830a1`. Its Python sources and lock match the freeze at `a8b0affb9f679d5aa998d0c29750e34a7ef141d1`. The [release lock](../evaluation/release-lock.json) records the settings and fingerprints. The environment used Windows, Python 3.12 and local Ollama 0.40.26. The runner checked the full model digest.

- Keywords searched the five fictional Harborlight notes using each original question. Folio returned up to three passages. Query rewriting, nearby sentences, citation repair and BM25 reuse were off.
- Qwen 2.5 0.5B ran on CPU with seed 42, temperature 0 and four threads. The standard citation verifier and refusal rules remained enabled.
- Each question went through normal search once, in order. The model received no reference answers or privileged access to the required passages.
- The [grading rubric](v2-evaluation.md) was frozen before the run. Its authorization note describes that earlier stage. The file remains unchanged because its fingerprint is part of the freeze.

The runner checked the Python sources, parsed demo corpus, rubric, dependency lock, key API package versions, model and generation settings before reading questions and again before saving results. The local report records the Git commit and environment.

## Safe rehearsal

Use a separate checkout of the original `v2.0` tag for this rehearsal. The API version change on `main` changed the source fingerprint, so the frozen runner rejects that checkout before reading questions. Keep the original release lock intact.

Start the local Ollama service. From the root of the tagged checkout, run the following command.

```powershell
.\.venv\Scripts\python.exe release_runner.py --practice
```

The runner posts each practice question and fixed settings to the real FastAPI `/answer` route through an in-process test client. It requires no browser or listening Folio server. Ollama receives only the original question and selected source text. Reference answers and required IDs stay outside the prompt. HTTP failures, mismatched sources and model errors stop the run without a score.

Each rehearsal gets a separate ignored directory under `benchmarks/v2/release-runs/`. Keep these records local.

| File | Purpose |
|---|---|
| `report.json` | Frozen settings, evidence, ranked IDs, displayed answers, citations, timings and run metadata |
| `scores.json` | Automatic retrieval, refusal and latency metrics |
| `review.json` | Editable scoring sheet for the displayed responses |

The primary metric is complete required evidence in the top three on answerable questions. Report false refusals on answerable questions and correct refusals on absent questions separately. A verified quote alone does not establish correctness. Semantic grades start empty. For offline scoring, edit only the four review fields described in the rubric and use `release_runner.py --grade RUN` with the printed directory name. This validates the sheet against the saved report without calling the model.

## Release safeguards

The completed run used the practice key format and the frozen demo sources. The runner required explicit interactive confirmation and reserved a fixed output directory before reading the questions. The reservation blocks a second attempt in this checkout. Keep it in place. CI and the app do not perform a final evaluation.

The detailed responses, reviewer notes and reservation stay local. The aggregate summary contains no question text or per-question records. The source question file was already tracked on the original main branch, so its historical secrecy cannot be established. Future development informed by these results needs fresh held-out questions for an independent assessment.
