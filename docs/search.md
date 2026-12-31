# Search and ranking

![How the microphone question leads to a specific passage](folio-passage-retrieval.svg)

## How ranking works

The [optional rewriting control](v2-rewriting.md) can search a local paraphrase or fuse its ranking with the original. It starts disabled. Invalid rewrites fall back to the submitted question. Inspect a changed query before relying on its results. Answer drafting always receives the original question.

[retrieval.py](../retrieval.py) splits at blank lines and Markdown ATX headings with one to six hash marks. Each paragraph inherits the latest heading. Internal line breaks and Markdown text are retained. This small parser does not interpret underline-style headings, code fences, lists or tables specially.

The filename and one-based paragraph position form an ID such as `field.md:007`, displayed as **field.md · ¶ 007**. Adding a different file leaves existing IDs alone. Renaming a file or inserting an earlier paragraph in it can change IDs. Keep the comparison corpus fixed.

1. Extract lowercase runs of Unicode letters and numbers. Punctuation, underscores and hyphens separate words.
2. Build an inverted index mapping each word to a set of paragraph IDs. Index the heading and body together. Filenames supply attribution only.
3. Look up each distinct query word once. A `collections.Counter` adds one point to every ID in its posting set. Repetition in any field adds no points. Common words count. There is no stemming, synonym expansion or stop-word filtering.
4. Sort positive scores descending, then sort ties by ascending ID string. Return at most three and never pad with zeroes. A number is a count of matching terms, never a probability.
5. Literal mode trims the query ends and compares the entire lowercased string as a substring of either heading or body separately. Internal spacing, punctuation and word order matter. Each match scores one, with the same tie rule. The app prompts for input if there are no words and caps input at 500 characters.

**BM25** is an optional ranking method. [bm25.py](../bm25.py) uses SQLite FTS5 to give uncommon terms more weight while accounting for passage length and repeated words. It looks for any distinct query word, searches the same headings and text, and breaks ties by paragraph ID. Higher displayed BM25 scores rank first. They are neither word counts nor confidence percentages. If FTS5 is unavailable, choose Keywords or Literal phrase.

**Embeddings** uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) (Apache 2.0). [embeddings.py](../embeddings.py) turns each heading and paragraph into a normalized 384-number vector. NumPy compares the query vector with each row using cosine similarity. It keeps up to three positive scores in the chosen file scope and breaks ties by ID. Similarity is not a probability. A highly ranked passage can still be unrelated to the answer.

The encoder uses the first 256 tokens, including special tokens, for each passage or question. Long passages keep their original IDs and full displayed text. The page reports how many passages were shortened for encoding. For a phrase near the end of a long passage, try Keywords or Literal phrase.

**My notes** keeps the keyword and BM25 indexes in session memory. Switching to the demo clears the private session indexes. On each search Folio checks file identity, size and modification time. It rereads changed files and retries temporary access errors, keeping readable files available. Saved vectors are reused only when the ordered headings and passage text match. For example, editing one of two books rebuilds only that book's vectors. A change to the MiniLM weights, tokenizer, configuration or encoding settings invalidates saved vectors. Evaluation runs bypass the cache.

**Local storage.** Embeddings uses one file per source in the Git-ignored `.folio-cache/` folder. The demo and personal notes use separate entries. Files contain vectors, a truncation count and an integrity check, with hashed filenames. Treat them as sensitive, unencrypted data. Keep the folder out of backups you share. Removing a note excludes it from search but its cache file may remain. To clear all saved vectors, close Folio and remove only `.folio-cache/`. The next Embeddings search will rebuild it. Damaged entries rebuild automatically. If saving fails, search continues in memory.

**Combined** uses [reciprocal rank fusion](../combined.py). Each search contributes up to 20 passages from the selected files. A passage earns `1 / (60 + rank)` from each list it appears in. Folio adds those points, breaks ties by paragraph ID and shows the top three. Each result shows the two original ranks and the total RRF score. The score measures agreement and position, not confidence in an answer. This option needs both SQLite FTS5 and the same local MiniLM setup as Embeddings.

**Reranked** takes the first 20 passages from Combined in the selected file scope. The [cross-encoder](../rerank.py) reads the question alongside each heading and passage. It sorts by its own score and keeps the Combined order for ties. Scores can be negative and are not probabilities. The model reads up to 512 tokens for each pair. Results still show the full original passage. Reranking cannot recover evidence outside that shortlist.

## Retrieval evaluation

**[Reranking comparison](../benchmarks/reranked.md)** · See where the second pass gained or lost evidence, how long searches took and how much memory each method used.

**[Combined search comparison](../benchmarks/combined.md)** · On validation, BM25 found complete evidence for **20/30**, Embeddings **29/30** and Combined **25/30**. Combining the lists can push down a good match found by just one method. See the [rankings, individual ranks and timings](../benchmarks/combined-results.json).

**[Three-method comparison](../benchmarks/embeddings.md)** · On the same validation collection, Embeddings retrieved complete evidence for **29/30 (96.7%)** answerable questions. It found 9/10 paraphrases and both passages in 8/8 two-part questions. All three methods returned results for all 12 absent facts. Read the source before relying on a match. [Full rankings and scores](../benchmarks/embeddings-results.json) include timing and memory measurements.

**[BM25 comparison and case review](../benchmarks/bm25.md)** · On the 30 answerable validation questions, BM25 found every required passage in the top three for 20/30 (66.7%), compared with 17/30 (56.7%) for Keywords. Both returned results for all 12 absent facts. On practice, BM25 found 8/11 (72.7%) and Keywords found 7/11 (63.6%). See [all ranks and scores](../benchmarks/bm25-results.json).

### Original practice baseline

**Keyword search retrieved every required passage in the top three for 7 of 11 answerable questions (63.6%).** It found all four direct lookups and both two-passage answers. All four misses were paraphrases.

The benchmark uses [14 practice questions](../evaluation/practice.json) against the same 40 paragraphs in five fictional notes. Each method receives the full question unchanged. The answer key specifies the exact paragraph IDs required for each question. Three questions deliberately have no supporting evidence.

| Metric | Keyword search | Literal phrase search |
| --- | ---: | ---: |
| Complete evidence in the top 3, all answerable questions | 7/11 (63.6%) | 0/11 (0%) |
| Direct lookups | 4/4 (100%) | 0/4 (0%) |
| Paraphrases | 1/5 (20%) | 0/5 (0%) |
| Two-passage questions | 2/2 (100%) | 0/2 (0%) |
| False positive rate on unanswerable questions | 2/3 (66.7%) | 0/3 (0%) |
| Identical results after rebuilding the index | 14/14 (100%) | 14/14 (100%) |

### How to interpret the metrics

- **Complete evidence rate at 3** counts an answerable question as a hit only if every required paragraph ID appears in the first three results. For a two-passage question, finding one source counts as a miss. The first row combines the next three groups.
- **False positive rate** divides the number of unanswerable questions that returned at least one passage by the number of unanswerable questions. Lower is better. A question about late fees returned the microphone return rule, which gives a deadline but says nothing about fees.
- **Repeatability** compares ordered passages, source details and scores across two independent index builds. Repeating the same mistake still counts as consistent.

Literal search returned nothing for all 14 questions because none occurred verbatim in a heading or passage. This explains both its zero false positives and its zero evidence hits. Keyword search handled exact vocabulary well but missed “rented mics” when the note said “borrowed microphones”.

These results describe a small practice set with some shared evidence. The [30-question final run](v2-release.md) is reported separately. Neither set measures performance on personal books. PDF and Word support is tested separately. See the [worked examples](../baseline/README.md) and [ranked passages and scores](../baseline/practice-results.json).
