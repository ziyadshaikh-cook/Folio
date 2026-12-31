# Folio 2.0 · Architecture and release checks

**[Final evaluation completed](v2-release.md)** · Keywords retrieved complete evidence for 22/25 answerable questions. The reviewer gave 5/25 full credit and 2/25 partial credit. Folio refused the remaining 18 and correctly declined all five questions without evidence. The sections below record development and release checks separately.

Development started on `feature/folio-v2` from `622477ee646a919610ced9fbc6c77a12b6c2561c`. That rollback point is newer than the original v1.0 tag.

After tagging `v2.0`, we updated the API version on `main` to `2.0.0`. The tag and the evaluated build report `2.0.0-rc.1`. Only the version label changed in the application. The [evaluation report](v2-release.md) still describes the original run.

## Recommended configuration

Run one local worker with Keywords, original query, top three, Qwen CPU only on explicit request, default context, repair off and demo index reuse off. Use Embeddings as the strongest optional validation retrieval method. A high retrieval score did not establish answer quality. No setting was promoted from practice results. A file boundary breach or unsupported change to verification is a release blocker. Rewriting would need better validation coverage, preserved meaning and acceptable latency before reconsideration.

## How a request moves

![Folio local search architecture](folio-architecture.svg)

The diagram follows the running app at `0a152d8`. Both entry points call Python functions directly. The app does not send its searches through the API. Solid arrows show the search path. Dashed arrows show optional answer drafting.

| Connection | Implementation |
|---|---|
| Streamlit → search | [app.py](../app.py#L298) passes the selected method, file and session state. |
| FastAPI → search | [api.py](../api.py#L253) sends a validated local request to the same service. |
| Documents → search | [service.py](../service.py#L87) reads files from the selected collection through [retrieval.py](../retrieval.py#L99). |
| Search → passages | [app.py](../app.py#L339) and [api.py](../api.py#L276) use the ranked hits, capped at [three](../retrieval.py#L15). |
| Passages → local draft | [app.py](../app.py#L353) and [api.py](../api.py#L288) pass the question and passages to [pipeline.py](../pipeline.py#L44). [answers.py](../answers.py#L100) calls Ollama. |
| Draft → citation check | [pipeline.py](../pipeline.py#L59) compares proposals with the supplied sentences using [refusal.py](../refusal.py#L35). |

The detailed flow below includes optional retrieval methods and offline scoring. Tests, documentation, assets and build configuration sit outside the request path.

Previously Streamlit selected all six methods and called drafting directly. The API rebuilt a keyword index per call. Now the interface owns presentation and session state, while service.py selects the indexes for either client. The evaluator reuses the existing independent comparison indexes, and pipeline.py runs the same checked answer path for UI, API and paired trials.

```mermaid
flowchart TD
  UI[Streamlit session] --> S[Shared service]
  API[Loopback FastAPI] --> S
  S --> D[Discover allowed files and read passages]
  D --> I[Keyword index, SQLite FTS5, optional MiniLM vectors]
  S --> Q[Original question retained]
  Q --> W{Rewrite enabled?}
  W -->|No or invalid| R[Scoped retrieval]
  W -->|Yes| L[Local paraphrase without evidence]
  L -->|New query or two searches| R
  I --> R
  R --> H[Keyword, phrase, BM25, dense or hybrid RRF]
  H --> X[Optional cross-encoder on 20 candidates]
  X --> T[Optional query fusion and top three]
  T --> C[Select sentences and filter instructions]
  Q --> C
  C --> G[Local Ollama draft]
  G --> V[Bind sources and verify each claim]
  V --> A[Checked quotes or refusal]
  G -->|Transport failure| E[Separate service error]
  K[Fictional answer key] --> J[Offline scoring and review]
  K -. Oracle IDs only .-> O[Look up known paragraphs]
  O -. Diagnostic only .-> C
  A --> J
  API --> M[Local bounded metrics]
```

Search can return at T without contacting an answer model. No usable context yields a refusal without sending a prompt. Neither client accepts model URLs or arbitrary document paths. The normal search and generation paths never receive the answer key.

## 0 · Baseline

The roadmap and catalog guides 41–43 agree on in-place measurement first. The graph contained Python source and tests only. Graph refreshes use explicit root Python files and tests only. No private collection or reserved test data was used. The test suite exercises temporary substitutes for private files.

Windows 11, Python 3.12.10, 12 logical CPUs, about 15.7 GiB RAM. Existing local encoder, cross-encoder, Qwen 2.5 0.5B (a8b0c5157701) and Llama 3.2 (a80c4f17acd5) were available. Docker was initially unreachable from the sandbox. The engine was available outside it. 157 tests passed, no skips. Ruff and pip check passed.

In benchmarks/v2/baseline, evaluate.json matches the original baseline, compare.json and retrieval.json are independent all-method comparisons. The sandbox connection failure is preserved in evaluate_answers.json. Use qwen.json for actual local execution. Ordered keys and scores were repeatable through every warm repetition. All five methods made matches on every absent validation case. The original API rebuilt a keyword index per call. The UI reused private session indexes and local per-file vectors. Both shared readers. Only the UI handled richer search and answers. The four-question paired runner already distinguished refusals from service errors but did not cover the collection.

## 1 · Paired answers

The new test module first failed to import rag_eval. After adding pipeline.py, experiments.py, rag_eval.py, evaluation/development-phrases.json and extending answers.py, retrieval.py and evaluate_answers.py, 162 tests passed. The original default and historical reports remain intact. See [evaluation](v2-evaluation.md) and the two run directories in benchmarks/v2/answers. P01 has the right sentence and an irrelevant second cable claim. The verifier drops the entire draft. P05 lacks the required keyword candidate. P02 shows why strict phrase scoring needs review.

## 2 · Query rewriting

The new tests initially failed to import rewriting.py. With guarded rewriting, paired comparisons and UI integration, 181 tests passed. A separate synthetic harm case brought the rewriting module to 20 tests. [Every method tied its original validation score](v2-rewriting.md). A median 385 ms of extra work and wording risks favor the original query. No setting changes followed the practice gain.

## 3 · Shared clients

The new retrieval field initially returned 422. The shared service, typed requests and responses, model checks and Compose changes passed 193 tests. The old method field still returns 422. The UI and API agreed on ordered IDs in six method tests with synthetic model scores. A separate native check exercised all six methods with installed weights and a verified Qwen answer.

Both isolated Docker Desktop builds passed container health checks using an empty temporary document mount. The lightweight API returned the microphone rule, a checked backup answer and 503 for unavailable model searches. The CPU override mounted existing weights read-only and returned 200 for all five ranked methods and the checked answer. These live checks preceded Phase 4 instrumentation. The final allowlist was checked against transitive local imports. Desktop was left under user control. The optional image requires Linux CPU packages and disk space. Persistent vector volumes remain sensitive. See [API, setup and troubleshooting](v2-api.md).

## 4 · Profiling and bounded traffic

The load runner was absent in the first test. A separate regression reproduced two database builds for identical demo content. The initial implementation and parity checks passed 200 tests, 91.56% statement coverage. One opt-in optimization reduced median server time in matched BM25 workloads. Single-client throughput and some client tail latencies worsened. The cache never stores queries. The [full measurements](v2-performance.md) retain the deliberate timeout, heavy queue rejection and unresolved difference between the first two answer digests.

## 5 · Evidence for release review

At code commit `52fed3a` all **207 tests passed** in 58.96 seconds, including the 157 original tests. Statement coverage was 93.27% across all 25 root Python modules. A separate allowlisted copy without any model weights passed 205 tests and skipped just the two real MiniLM and reranker checks. That copy used the existing Python environment. Python compilation, Ruff lint and formatting, Ruff security rules, pip check, both Compose configuration checks and Git whitespace checks passed. A scoped credential-pattern scan found no matches. Hosted CI and external advisory scanning remain unverified.

Review found that a human could mark a refusal as correct, that the CI checkout lacked explicit exclusions, and that disabling detailed profiling hid queue time from total duration. Regression tests reproduced the issues before the fixes. The temporary load server now has its own empty collection as well as an isolated vector cache. The [post-review smoke run](../benchmarks/v2/performance/rc-smoke/report.json) completed 40/40 valid searches and rejected all 20 deliberately invalid requests. No private documents were used. The [CI checkout](../.github/workflows/ci.yml) now explicitly excludes the reserved file, private notes and cache using [sparse checkout](https://github.com/actions/checkout/blob/v4/README.md).

The frozen practice JSON reproduced exactly. [Regression results](../benchmarks/v2/verification/rc1.json) at `455a99f` match all 280 ordered result lists and scores from [the original working commit](../benchmarks/v2/baseline/compare.json) across five methods and both splits. Subsequent code edits affected only request timing, the temporary load server and tests. Every independent rebuild and all 1,400 warm repetitions matched. Keywords, BM25, Embeddings, Combined and Reranked retrieved complete evidence on 17, 20, 29, 25 and 28 out of 30 validation cases respectively before and after. All five returned results for 12/12 absent questions. Literal practice stayed at 0/11 with 0/3 matches on absent facts.

### Answer evidence

Real local Qwen 2.5 0.5B, original Keywords, default context and verification, no repair. See [practice](../benchmarks/v2/answers/keyword-practice/report.json) and [validation](../benchmarks/v2/answers/keyword-validation/report.json). Oracle rows supply correct passages directly. The last column is the p95 for the timed pipeline after index setup. The oracle skips retrieval.

| Split and mode | All evidence in top 3 | Complete supplied evidence | Exact reference matches | False refusals | Correct refusals | Answers on absent facts | Valid copied claims | p95 ms |
|---|---|---|---|---|---|---|---|---|
| Practice retrieved | 7/11 | 7/11 | 3/11 | 7/11 | 3/3 | 0/3 | 4/4 | 2,347 |
| Practice oracle | — | 11/11 | 2/11 | 8/11 | 3/3 | 0/3 | 3/3 | 1,210 |
| Validation retrieved | 17/30 | 17/30 | 11/30 | 18/30 | 12/12 | 0/12 | 14/14 | 1,765 |
| Validation oracle | — | 30/30 | 11/30 | 17/30 | 12/12 | 0/12 | 15/15 | 1,267 |

[112 evaluations completed](../benchmarks/v2/answers/review.md) across 56 development questions in two modes. Exact matches can include extra text. Absent oracle cases receive no evidence and trivially refuse. Token counts for the evidence alone are unavailable. Practice P02 returned “behind the control room door” but missed “brass hooks”. Validation had 12 ranking failures and one candidate miss before preparation. With the correct evidence, 17 drafts still failed the verifier. Keep the refusal checks and investigate these drafts before changing search or claiming an improvement.

### Files and responsibilities

| Area | Modified | Added |
|---|---|---|
| Answer evaluation | answers.py, evaluate_answers.py, retrieval.py | pipeline.py, experiments.py, rag_eval.py, evaluation/development-phrases.json, tests/test_pipeline_eval.py |
| Rewriting | app.py | rewriting.py, evaluate_rewriting.py, tests/test_rewriting.py |
| API and containers | api.py, .dockerignore, Dockerfile, compose.yaml | service.py, compose.models.yaml, tests/test_backend.py |
| Measurements | bm25.py, combined.py, embeddings.py, protection.py, rerank.py | profiling.py, load_test.py, answer_parity.py, tests/test_performance.py |
| Release | README.md, docs/start-here.md, docs/verification.md, .github/workflows/ci.yml | tests/test_release.py, docs/v2-api.md, docs/v2-evaluation.md, docs/v2-rewriting.md, docs/v2-performance.md, docs/v2-handoff.md |
| New outputs only | None | benchmarks/v2/baseline, answers, query-rewriting, performance and verification |

All paths in the last row share the benchmarks/v2 prefix. To see individual files, run `git diff --name-status 622477e HEAD`. The original tests, historical reports, supplied evaluation keys and planning documents are unchanged. No model download, new mandatory package or external deployment is required.

### Local operation and rollback

1. Use the [Windows setup](setup.md#run-on-windows). Run `.\.venv\Scripts\python.exe -m streamlit run app.py` for the UI or `.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log` for the API.
2. Alternatively use `docker compose up --build -d --wait` or the [model override](v2-api.md#docker-desktop). Use the matching Compose files with down to stop. Do not delete cache volumes unless intentionally clearing them.
3. Stop native processes with Ctrl+C and check for unsaved work with `git status --short`. From a clean checkout, `git switch --detach 622477ee646a919610ced9fbc6c77a12b6c2561c` selects the pre-2.0 snapshot. Return with `git switch -`. Rebuild the selected version's containers when applicable. Switching branches leaves ignored local documents and caches in place.

### Remaining limitations and release gate

No accounts, remote access, destructive document routes, OCR, cloud telemetry or production deployment. Model availability probes cannot certify usable weights. Instruction filtering remains heuristic. Misleading quotations can pass. Heavy inference is serialized, there is no hard cancellation inside a native model, and repeated CPU benchmarks are sensitive to other work. Private documents are local and unencrypted. Local ports are accessible to other local processes. Model settings, the two test corpora and the small sample size limit generalization.

### Frozen release candidate

The [release protocol](v2-release.md) freezes code at `a8b0aff`, the model digest, generation options, demo notes, API dependencies and scoring rubric. Only the normal Keyword path is in scope. The [rewrite review](v2-rewriting.md) found changes in meaning. Rewriting and BM25 reuse remain off. The earlier BM25 discrepancy is unresolved and outside the selected configuration. Repeatability on the selected path is evidence for these practice questions only.

| Local check | Result |
|---|---|
| Python 3.12.10 | 219 tests passed, no skips, 92.69% statement coverage across 26 modules |
| Packaging | Both Docker builds passed UI and API health checks. All 32 build and Compose inputs matched the release files. The temporary project used an empty document mount and was removed. |
| Live container requests | Both builds found the microphone rule with Keywords and BM25 and verified the Friday midnight backup answer. The CPU build also found the rule with Embeddings, Combined and Reranked. |
| Two native practice rehearsals | 14/14 ranked lists, displayed responses and citations matched between runs. The rankings and displayed text also matched the earlier keyword practice run. |
| Practice quality | Complete evidence for 7/11 answerable cases, 7/11 false refusals, 3/3 correct refusals. These are existing practice questions and add no independent cases. |

The authorized run at `ef615e1` completed once with the frozen code and settings. The [aggregate results](../benchmarks/v2/final-summary.json) and [evaluation report](v2-release.md) summarize the saved responses. A separate local test of a clean file set without weights, private notes or the final key passed 217 software tests and skipped the two optional model checks. [GitHub Actions passed on the evaluated code and results documentation](https://github.com/ziyadshaikh-cook/Folio/actions/runs/52957888731).
