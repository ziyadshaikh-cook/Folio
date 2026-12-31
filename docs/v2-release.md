# Folio 2.0 · Frozen evaluation protocol

**Only practice has been rehearsed with the release runner.** The reserved evaluation and a GitHub push each require separate explicit authorization. The runner is excluded from the Docker images. No app screen, API endpoint or CI job starts a reserved evaluation.

## What is frozen

The release code is `a8b0affb9f679d5aa998d0c29750e34a7ef141d1`. The [release lock](../evaluation/release-lock.json) records the runtime settings and fingerprints. Use the Windows Python 3.12 environment from `requirements-lock.txt` with local Ollama 0.40.26. Keep the model installed locally. The runner checks its full digest.

- Use the five fictional Harborlight notes, original question, Keywords and the top three passages. No query rewriting, nearby sentences, citation repair or BM25 reuse.
- Run Qwen 2.5 0.5B on CPU with seed 42, temperature 0 and four threads. Keep the existing citation verifier and refusal rules.
- Run each question once in order. Do not supply the reference passages directly. No alternate configurations, tuning or best-of retries.
- Use the [existing rubric](v2-evaluation.md) for semantic review. Require all requested details, including the complete reference location. Accept equivalent wording with citation support.

The runner checks the Python sources, parsed demo corpus, rubric, dependency lock, key API package versions, model and generation settings before reading questions and again before saving results. The report records the actual Git commit and environment. Use a clean checkout and check the code against the frozen commit. Git metadata shows the reserved path already existed on the original main branch. Development exclusion does not establish that the questions were historically secret.

## Safe rehearsal

Start the local Ollama service. From the repository root, run the following command.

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

## Reserved run safeguards

After separate authorization, use the dedicated final option from a local interactive terminal. It requires an exact confirmation, rejects CI and abbreviated flags, and reserves a fixed output directory before reading the question file. An existing reservation blocks a second attempt in this workspace, including after an interruption. This safeguard applies only to this checkout. Do not clear the reservation or retry automatically.

The runner assumes the practice key format and the same fictional corpus. The reserved file has not been inspected to confirm compatibility. If the schema or sources differ, stop and report that limitation. Keep detailed output out of Git and use aggregate results for reporting. Never use final outcomes to select parameters.
