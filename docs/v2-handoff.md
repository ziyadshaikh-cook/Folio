# Folio 2.0 release candidate work log

Base and rollback point on main is `622477ee646a919610ced9fbc6c77a12b6c2561c`. The checkout was clean. Work stays on `feature/folio-v2` with local checkpoints. The original v1.0 tag is older. No publishing or history rewrite.

## 0 · Baseline

The roadmap and catalog guides 41–43 agree on in-place measurement first. The graph contained Python source and tests only. Graph refreshes use explicit root Python files and tests only. No private collection or reserved test data was used. The test suite exercises temporary substitutes for private files.

Windows 11, Python 3.12.10, 12 logical CPUs, about 15.7 GiB RAM. Existing local encoder, cross-encoder, Qwen 2.5 0.5B (a8b0c5157701) and Llama 3.2 (a80c4f17acd5) were available. The Docker CLI was present with the engine initially stopped. 157 tests passed, no skips. Ruff and pip check passed.

In benchmarks/v2/baseline, evaluate.json matches the original baseline, compare.json and retrieval.json are independent all-method comparisons. The sandbox connection failure is preserved in evaluate_answers.json. Use qwen.json for actual local execution. Ordered keys and scores were repeatable through every warm repetition. All five methods made matches on every absent validation case. The original API rebuilt a keyword index per call. The UI reused private session indexes and local per-file vectors. Both shared readers. Only the UI handled richer search and answers. The four-question paired runner already distinguished refusals from service errors but did not cover the collection.

## 1 · Paired answers

The new test module first failed to import rag_eval. After adding pipeline.py, experiments.py, rag_eval.py, evaluation/development-phrases.json and extending answers.py, retrieval.py and evaluate_answers.py, 162 tests passed. The original default and historical reports remain intact. See [evaluation](v2-evaluation.md) and the two run directories in benchmarks/v2/answers. P01 has the right sentence and an irrelevant second cable claim. The verifier drops the entire draft. P05 lacks the required keyword candidate. P02 shows why strict phrase scoring needs review.
