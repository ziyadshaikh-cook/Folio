# Reranking the first 20 Combined passages

**Reranking improved on Combined in both fictional collections. Embeddings alone found complete evidence more often and was faster.** Keywords remains the default. This experiment measures retrieval, so a result does not establish that an answer is correct.

## Practice

| Method | Complete top 3 | MRR@3 | Results on absent facts | Median | p95 | Peak memory |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | 8/11 (72.7%) | 0.727 | 2/3 | 0.19 ms | 0.90 ms | 21.9 MiB |
| Embeddings | 11/11 (100%) | 1.000 | 3/3 | 4.43 ms | 5.52 ms | 429.7 MiB |
| Combined | 9/11 (81.8%) | 0.818 | 3/3 | 4.93 ms | 6.17 ms | 430.1 MiB |
| Reranked | 10/11 (90.9%) | 0.909 | 3/3 | 82.56 ms | 109.40 ms | 531.3 MiB |

Compared with Combined, Reranked gained P05 and lost none. The matching passage moved from fourth to first. On P07 it moved from twelfth to ninth, still outside the three displayed results.

## Validation

| Method | Complete top 3 | MRR@3 | Results on absent facts | Median | p95 | Peak memory |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | 20/30 (66.7%) | 0.728 | 12/12 | 0.13 ms | 0.17 ms | 22.3 MiB |
| Embeddings | 29/30 (96.7%) | 0.950 | 12/12 | 4.98 ms | 6.20 ms | 436.3 MiB |
| Combined | 25/30 (83.3%) | 0.789 | 12/12 | 5.27 ms | 6.96 ms | 436.5 MiB |
| Reranked | 28/30 (93.3%) | 0.928 | 12/12 | 89.29 ms | 113.09 ms | 534.8 MiB |

Reranking gained four paraphrases over Combined. V16 moved from fourth to second, V18 from seventh to first, V19 from sixth to second and V21 from fourth to first. It lost V29. The two required passages moved from ranks 2 and 3 to ranks 1 and 5. V23 remained incomplete at ranks 1 and 6.

All four methods found 12/12 direct facts. Reranked found 10/10 paraphrases and 6/8 two-passage answers. Embeddings found 9/10 and 8/8 respectively. With so few questions, a single change has a visible effect on the percentages.

## How the settings were selected

Only validation questions were used for selection. With the paragraph alone and with the heading plus paragraph, the [cross-encoder](../rerank.py) found 28/30 complete answers. The heading improved MRR@3 from 0.906 to 0.928, so the full run used heading plus paragraph. Validation therefore estimates performance on the selection set.

Combined still takes up to 20 candidates from each search and uses reciprocal rank fusion with k = 60. The reranker takes the first 20 **after** fusion. The question and passage together use up to 512 tokens. The CPU model processes batches of eight with up to four threads. It sorts raw model scores from highest to lowest, retaining the earlier order on a tie. The model cannot recover a passage outside these 20.

## Measurement and reproduction

A complete hit needs every required paragraph ID in the first three. MRR@3 averages the reciprocal position of the first correct paragraph on answerable questions, scoring zero if missing. An absent question counts separately when any passage appears.

After [installing both local models](../docs/setup.md#optional-offline-reranking), run the following from the repository root in PowerShell. Each invocation prints fresh rankings and scores for one method and collection.

~~~powershell
foreach ($split in 'practice','validation') {
    foreach ($method in 'bm25','embeddings','combined','reranked') {
        .\.venv\Scripts\python.exe -B compare.py --split $split --method $method
    }
}
~~~

Each method and collection ran in a fresh Python process on Windows. After a warm-up pass, five repetitions per question gave 70 practice and 210 validation samples per method. The original runner checked ordered passages and scores after rebuilding the index. The current runner also compares each timed result with its warm-up result. Its JSON reports matching repetitions in `timed_identical`, total repetitions in `timing_ms.samples`, and matching questions after a rebuild in `identical`. Median and nearest-rank p95 include all search and scoring steps, excluding file loading, index construction, model startup and rendering. Peak memory is the process peak working set through timed searches, measured separately using the Windows process memory counters. The CLI reports search timings, not process memory. Timings and memory depend on the machine and other workloads.
