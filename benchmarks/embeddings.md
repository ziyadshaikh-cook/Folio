# MiniLM and NumPy retrieval on CPU

**MiniLM found every required passage in the top three for 29 of 30 answerable validation questions.** BM25 found 20 and Keywords found 17. All three methods returned passages for all 12 missing facts. The results measure passage retrieval on fictional notes. They do not measure answer accuracy or the ability to refuse unsupported questions.

[All ranked IDs, scores and timings](embeddings-results.json) · [Practice questions](../evaluation/practice.json) · [Validation answer sheet](../evaluation/validation/answer-sheet.md)

## How the comparison works

All three methods receive identical questions and original paragraphs. The [embedding index](../embeddings.py) joins each heading with its paragraph and applies [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The encoder averages token representations while ignoring padding, then normalizes each row. NumPy compares the question with every row by dot product. A higher cosine score means the two texts are closer in the model's representation. It does not establish that the paragraph proves an answer.

Each method returns up to three positive scores, with paragraph IDs breaking ties. No rankings are combined. A complete hit needs all required IDs. MRR@3 averages the reciprocal rank of the first correct ID on answerable questions, with zero for a miss. A false positive means at least one result appeared for a missing fact.

| Practice · 40 passages | Keywords | BM25 | Embeddings |
|---|---:|---:|---:|
| Complete evidence | 7/11 (63.6%) | 8/11 (72.7%) | 11/11 (100%) |
| Direct | 4/4 | 4/4 | 4/4 |
| Paraphrases | 1/5 | 2/5 | 5/5 |
| Two passages | 2/2 | 2/2 | 2/2 |
| MRR@3 | 0.636 | 0.727 | 1.000 |
| False positives | 2/3 | 2/3 | 3/3 |
| Identical results after rebuilding | 14/14 | 14/14 | 14/14 |

| Validation · 72 passages | Keywords | BM25 | Embeddings |
|---|---:|---:|---:|
| Complete evidence | 17/30 (56.7%) | 20/30 (66.7%) | 29/30 (96.7%) |
| Direct | 12/12 | 12/12 | 12/12 |
| Paraphrases | 2/10 | 3/10 | 9/10 |
| Two passages | 3/8 | 5/8 | 8/8 |
| Answerable questions with explicit codes | 3/4 | 2/4 | 4/4 |
| MRR@3 | 0.667 | 0.728 | 0.950 |
| False positives | 12/12 | 12/12 | 12/12 |
| Identical results after rebuilding | 42/42 | 42/42 | 42/42 |

The code subset contains V01, V07, V23 and V24, already included in the totals. Small collections make these rates sensitive to individual questions. A second run reproduced every ID and score. The original practice snapshot and the saved BM25 rankings also matched.

## Examples to inspect

- **P05, rented mics.** MiniLM ranked [the microphone return rule](../notes/field.md#microphone-returns) first. Both word-based methods missed it.
- **V19, shooting stars.** The question shares no words with the expected passage. MiniLM found [the meteor tally instruction](../evaluation/validation/notes/logs.md#meteor-blanks) first.
- **V24, OR-11.** MiniLM ranked the [tripod deadline](../evaluation/validation/notes/requests.md#tripod-requests) first and [pickup desk](../evaluation/validation/notes/loans.md#tripod-pickup) second. BM25 ranked the pickup rule fourth, behind the camera and binocular deadlines.
- **V16, Cedar Ridge.** MiniLM returned a map and two shuttle passages. Only BM25 found [the wooden owl meeting point](../evaluation/validation/notes/fieldwork.md#cedar-meeting-point) in the first three. This was MiniLM's only answerable validation miss.
- **V31, telescope deposit.** The top embedding hit was a pickup location with cosine 0.664. No passage gives a deposit amount. The score was higher than the correct meteor hit for V19 (0.453).

## Cost on the test laptop

Windows x64, Python 3.12.10, PyTorch 2.16.0+cpu, Transformers 5.27.1, NumPy 2.5.5. The encoder used batches of up to 16, at most four CPU threads and 256 tokens per input. No benchmark passage was truncated. The float32 vectors alone occupied 60 KiB for practice and 108 KiB for validation.

| Collection and method | Build ms | First query ms | Warm median ms | Warm p95 ms | Peak process MiB |
|---|---:|---:|---:|---:|---:|
| Practice · Keywords | 0.48 | 0.062 | 0.016 | 0.054 | 19.08 |
| Practice · BM25 | 1.22 | 0.238 | 0.068 | 0.267 | 19.77 |
| Practice · Embeddings | 9,328.58 | 6.868 | 7.037 | 9.816 | 430.89 |
| Validation · Keywords | 0.68 | 0.064 | 0.030 | 0.039 | 18.98 |
| Validation · BM25 | 0.93 | 0.167 | 0.136 | 0.305 | 19.87 |
| Validation · Embeddings | 8,699.98 | 9.212 | 8.417 | 10.534 | 435.98 |

Each row used a fresh process with Python network connections blocked. Build time includes model loading where applicable and excludes reading the files. Each question had one warm-up and five timed repetitions, giving 70 practice and 210 validation samples per method. The nearest-rank p95 is the time by which 95% of searches finished.

Windows GetProcessMemoryInfo supplied peak working set for the whole benchmark process. GlobalMemoryStatusEx sampled available memory about every 50 ms. The lowest sample was 3.42 GiB. These external measurements are included in the saved JSON. The portable comparison command measures rankings and time.

In a separate Streamlit AppTest run on the demo, the first switch to Embeddings took 8.22 seconds. Five subsequent searches had a median of 30.34 ms including the app rerun. Peak process memory reached 452.1 MiB. Browser rendering and large personal PDFs were outside this test. Startup varied across launches. A fresh verification process took 30.65 seconds for its first embedding build and 0.30 seconds to index the validation collection with the model already loaded.

## Reproduce

Follow the [optional installation steps](../docs/setup.md#optional-offline-embeddings). Run `python -B compare.py --method all` for both collections. For a separate process per method, run `python -B compare.py --split validation --method embeddings` and repeat with `keyword` or `bm25`. The all-method run shares loaded model weights across collections. Expect timing differences between runs.
