# Folio verification record

The acceptance criteria came from the project brief. A reader must be able to trace each result to its original passage, compare search methods, see an honest empty state and evaluate practice without exposing the final questions.

## Test evidence

Tests were written first. The initial `python -m pytest -q --continue-on-collection-errors --tb=short` reported missing retrieval and evaluation modules and no app script. The app test location was corrected to resolve relative to the test file and the missing script was confirmed at the project root. The first implementation passed 17 engine and evaluation tests, then two Streamlit tests. The frozen-report comparison initially failed on the absent snapshot. It passed when the matching practice report was recorded.

| Journey | Test evidence | Outcome |
| --- | --- | --- |
| Find the original paragraph in a stable local collection | `tests/test_retrieval.py` covers headings, paragraph boundaries, file order, BOM, invalid bytes and simulated symlinks | Passed |
| Rank consistently and compare against literals | Distinct words, ties, case, punctuation, empty input, missing words and exact substrings in the same suite | Passed |
| Count every required source and misleading results | `tests/test_evaluate.py` includes a second source below rank three, absent cases, changed source metadata, practice isolation and snapshot reproduction | Passed |
| Search in the app and switch collections | `tests/test_app.py` uses Streamlit AppTest with a temporary private collection, including markup, a broken file and an empty collection | Passed |
| Read actual results in the browser | On loopback, the two-source example returned scores 4, 3 and 2. Literal mode showed no matches for that question. “borrowed microphones” returned the expected single paragraph with score 1. | Passed |

The live browser exposed a difference from the test harness. Inline SVG was stripped, and default heading margins left large gaps. Local artwork is now embedded as image data and heading margins are explicit. The browser was checked again after both fixes.

## Full suite with PDF and Word support

The document tests generate their own fixtures in temporary folders. They exercise PDF page numbers, bookmarks, wrapped lines, empty pages, password protection, invalid files, Word headings and tables, and the expanded-size limit. Streamlit tests cover filtering, cache reuse, file removal, collection switching and access errors. The filter applies before the top-three cutoff in both search modes.

| Suite | Passed | Main checks |
| --- | ---: | --- |
| `test_retrieval.py` | 15/15 | Parsing, indexing, distinct terms, ties and literal phrases |
| `test_documents.py` | 15/15 | PDF and DOCX extraction, per-file filtering, isolation and error handling |
| `test_app.py` | 2/2 | Search interactions, collection selection and escaping |
| `test_evaluate.py` | 4/4 | Evidence scoring, split isolation, source checking and snapshot comparison |

All 36 tests passed with no skips. Statement coverage was 93/93 in the app, 98/98 in retrieval, 74/74 in the document readers and 39/39 in evaluation. These counts measure executed statements. They do not measure branch coverage, search relevance or resistance to every malformed input.

The collection regression test uses the same synthetic PDF in both folders. Only **My notes** retrieves its text. The test switches back to the demo and confirms the PDF no longer appears. Other tests cover whitespace-only PDF blocks, a renamed image and an access error that must not expose the full path.

Three separate runs of `evaluate.py` with different Python hash seeds produced identical output and reproduced the [saved practice report](../baseline/practice-results.json). The reserved answer key retained its original checksum and was never used for scoring. See the [metric definitions and denominators](../README.md#retrieval-evaluation).

Separate local checks covered two multi-hundred-page PDFs, including a search restricted to one file and another across both files. These smoke tests checked extraction and page citations. The books, queries and returned text are excluded from the repository.

## Original text-only checks

The [README](../README.md#verify-locally) has the exact commands. Windows, Python 3.12.10, Streamlit 1.69.0.

- Compilation, installed dependency consistency, Ruff lint and formatting passed.
- 21 tests passed, no failures or skips. All 180 measured application statements ran, including 75 in retrieval, 38 in evaluation and 67 in the app. This measures statement coverage only.
- Three independent runs of `evaluate.py` with three different `PYTHONHASHSEED` values produced byte-identical JSON. Each process also compared two independently loaded indexes.
- The server health check returned `ok` at `127.0.0.1:8501`. Effective configuration confirmed loopback binding, usage statistics and static serving disabled, and CORS and XSRF protections enabled. App review covered file selection, escaping, logging, input limits and collection isolation.
- The final key digest matched its value at creation. No final questions were evaluated. No real private documents were used in testing.
- The original build preceded Git initialization. No standalone type checker, deployment or remote application acceptance test was run.

## Publication checks

The review covered the Git ignore rules, source code, Streamlit configuration, bundled ZIP, tracked paths and commit contents. A local credential pattern scan supplements manual review. This is a limited check and cannot guarantee the absence of secrets. The personal collection contains only an empty placeholder in Git. Both published answer keys describe fictional notes and are outside the search folders. Keep private files out of the demo folder and the evaluation data.

Ruff security rules passed for all four application modules. During the original text-only review, a check of 42 locked package versions against [PyPI release metadata](https://docs.pypi.org/api/json/) returned one active advisory for Pillow 13.0.0. [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) concerns certain ImageMath operations and listed no patched version at review time. Folio accepts no image uploads and calls no ImageMath operations. That historical check does not cover the full current dependency set.
