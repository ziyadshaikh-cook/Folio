# Does combining BM25 and Embeddings help?

**Embeddings found complete evidence most often on both fictional collections.** Combined improved on BM25 by one practice question and five validation questions. It lost two practice questions and four validation questions compared with Embeddings. The sample is small and the questions were available during development.

[Ranked passages and scores](combined-results.json) · [Practice key](../evaluation/practice.json) · [Validation key](../evaluation/validation/answer-sheet.md)

## Results

A hit requires every passage in the answer key among the first three results. Expanding a neighbor does not earn credit. Missing facts are counted separately. Returning a related passage on an absent question is a false positive under this test.

| Practice, 40 passages | BM25 | Embeddings | Combined |
|---|---:|---:|---:|
| Complete evidence | 8/11 (72.7%) | 11/11 (100%) | 9/11 (81.8%) |
| Direct | 4/4 | 4/4 | 4/4 |
| Paraphrase | 2/5 | 5/5 | 3/5 |
| Two passages | 2/2 | 2/2 | 2/2 |
| MRR@3 | 0.727 | 1.000 | 0.818 |
| False positives | 2/3 | 3/3 | 3/3 |
| Identical after rebuilding | 14/14 | 14/14 | 14/14 |
| Warm search p95 | 0.09 ms | 5.02 ms | 5.55 ms |

| Validation, 72 passages | BM25 | Embeddings | Combined |
|---|---:|---:|---:|
| Complete evidence | 20/30 (66.7%) | 29/30 (96.7%) | 25/30 (83.3%) |
| Direct | 12/12 | 12/12 | 12/12 |
| Paraphrase | 3/10 | 9/10 | 6/10 |
| Two passages | 5/8 | 8/8 | 7/8 |
| MRR@3 | 0.728 | 0.950 | 0.789 |
| False positives | 12/12 | 12/12 | 12/12 |
| Identical after rebuilding | 42/42 | 42/42 | 42/42 |
| Warm search p95 | 0.16 ms | 5.77 ms | 6.14 ms |

## Why a good result can move down

[Combined](../combined.py) takes up to 20 results per method, after any file filter. Each list contributes `1 / (60 + rank)` starting at rank 1. A missing passage earns zero from that list. Folio adds the points by paragraph ID and breaks ties by ascending ID. The saved `source_ranks` pairs list BM25 first and Embeddings second. A null means the passage was outside that shortlist.

- **P08, asking for a song.** The rule in `programming.md:007` ranked seventh in BM25 and first in Embeddings. It earned `1/67 + 1/61` and finished first in Combined.
- **V23, the OR-17 deadline and pickup location.** Embeddings found both required passages in its first two places. The deadline ranked first in both lists. The pickup location in `loans.md:001` earned points only from Embeddings. Two other passages earned points from both lists and pushed the pickup location out of the top three. Finding the deadline alone did not count as a hit.

With these settings, even two twentieth-place votes give more points than a single first-place vote. Agreement can outweigh a strong match from just one method. Combined missed V16, V18, V19, V21 and V23. It returned passages for every absent fact in both sets.

## Reproduce the comparison

After [setting up MiniLM](../docs/setup.md#optional-offline-embeddings), run `.\.venv\Scripts\python.exe -B compare.py --method all` from the project root. This also runs the original Keywords baseline. The linked snapshot contains only BM25, Embeddings and Combined.

The evaluator uses the original headings, paragraphs and IDs, without the app's vector cache. It warms up each question, times five more searches per question on CPU and checks ordered results and scores after rebuilding. The 95th percentile covers 70 practice searches or 210 validation searches per method. It excludes index construction and UI rendering. Later builds can reuse model weights already in memory, so their build times are not cold startup comparisons.

MRR@3 averages the reciprocal position of the first required passage over answerable questions, with zero when missing. It can give full credit for finding only the first half of a two-passage question. Use complete evidence for that distinction.
