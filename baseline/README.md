# Folio retrieval baseline

## Answer key first

The fictional Harborlight Radio collection has 40 paragraphs in five files. The final key was written before the retrieval implementation. During authoring, the case counts and file, heading and paragraph references were checked against the notes. Thirty distinct evidence paragraphs belong to the final split and ten to practice. Rewordings of the same fact stay together. Both splits search the same full demo collection.

- `evaluation/final.json` holds 10 direct questions, 10 paraphrases of other facts, 5 questions requiring two passages and 5 absent facts. It was never submitted to either search method. Its original SHA-256 is `68f53fac5c89efdd6964c6cced6d4049d6982c2ff8b3205503a39aa8fd8e6c55`.
- [Practice](../evaluation/practice.json) has 4 direct, 5 paraphrased, 2 two-passage and 3 unanswerable questions. Each case records the expected answer and a list of evidence IDs, files and headings. Missing answers use `"absent"` with an empty list.
- [evaluate.py](../evaluate.py) has fixed input paths for the practice key and demo. It validates evidence references, rebuilds the index twice and compares ordered results including original text, metadata and scores. It has no option for running the final set.

## How to read the scores

For each answerable question, take the set of required paragraph IDs. Count one hit only when that whole set is a subset of the first three returned IDs. Divide hits by all answerable questions. Extra irrelevant results do not cancel a hit. For each absent fact, count one false positive if anything is returned, regardless of the number of passages. Divide by all absent questions. Consistency divides questions with identical ordered results on both builds by all questions.

| Practice group | Keyword hits | Literal hits |
| --- | ---: | ---: |
| Direct | 4/4 | 0/4 |
| Paraphrased | 1/5 | 0/5 |
| Two passages | 2/2 | 0/2 |
| All answerable | 7/11 | 0/11 |

Keyword search missed P05–P08. It returned misleading results on P12 and P13 and correctly returned nothing on P14. Literal search returned nothing for all 14 questions. Its zero false positives come with zero evidence hits because none of the full questions occur verbatim. Both methods produced identical results for 14/14 questions. The sample is small and several practice questions share evidence. These rates do not estimate performance on the final set.

## Interview demo

Keep [field.md](../notes/field.md#microphone-returns) open beside Folio. The original evidence in **Microphone returns** is

> Return borrowed microphones to the blue locker by noon on Monday. Coil each cable loosely before packing it.

| Practice question | Outcome and explanation |
| --- | --- |
| P01 · When should I return borrowed microphones? | **Hit.** `field.md:007` ranks first with 3 points for “return”, “borrowed” and “microphones”. The deadline is noon on Monday. |
| P05 · When must rented mics come back? | **Miss.** The same passage scores 0. The index cannot connect “rented” with “borrowed”, “mics” with “microphones”, or “come back” with “return”. Weather cover, Repeat slots and Interview paperwork score 1 each for “when” or “must”. |
| P11 · When does the archive backup run and where should I return borrowed microphones? | **Complete hit.** `field.md:007` scores 4 and `archive.md:007` scores 3. Together they supply the blue locker and Friday at midnight. `archive.md:002` scores 2 on “the” and “and” alone. |
| P12 · How much is the late fee for borrowed microphones? | **False positive.** `field.md:007` scores 3 on “the”, “borrowed” and “microphones”. It says nothing about fees. |
| P14 · Wheelchair rental prices? | **Correct empty result.** Neither method finds a match. |

The [machine-readable report](practice-results.json) includes every question, answer, source reference, ranked original passage and score for both methods.

## Carry forward

Keep [the Folio baseline archive](folio-baseline.zip) as a frozen copy of the search code, demo notes, practice data, tests, UI, environment pins and practice results. It deliberately excludes the final key, private notes and virtual environment. Extract it to a separate directory to restore the reference implementation. Keep the original final key separate.

Use only the practice questions to develop a new retrieval method. Before opening the final questions, freeze the alternative, check that both methods use the same paragraphs and IDs, and check that Folio still reproduces the saved practice results. Then run the joint comparison on the final set once, preserving raw ranked passages for both systems. Keep new output separate from this directory.
