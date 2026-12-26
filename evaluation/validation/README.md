# Northbank Astronomy Club

**Draft for review.** This set of 42 questions about a fictional course is a separate collection for choosing Folio's search settings. No questions have been scored. Start with the [answer sheet](answer-sheet.md). Check the question, answer and quoted source together. Send corrections by ID and approve the set before any benchmark run.

| Question type | IDs | Count | What makes a complete answer |
|---|---|---:|---|
| Direct | V01–V12 | 12 | One matching passage |
| Paraphrased | V13–V22 | 10 | One matching passage despite different wording |
| Two passages | V23–V30 | 8 | Both required passages |
| Unanswerable | V31–V42 | 12 | A clear statement that the information is missing |

## What belongs in the search index

Use **only the six Markdown files in [notes/](notes/)**. Each has 12 passages. They include near matches, such as OR-17 and OR-71, two different ridges, and separate rules for lunar and planet images. A passage about a similar object can give the wrong time or location. There are 72 passages in total, 38 cited as required evidence and 34 additional passages.

| File | Subject |
|---|---|
| [requests.md](notes/requests.md) | Booking codes, deadlines, extensions and equipment kits |
| [loans.md](notes/loans.md) | Pickup and return locations, lockers and damaged equipment |
| [fieldwork.md](notes/fieldwork.md) | Shuttle trips, weather changes, landmarks and field maps |
| [imaging.md](notes/imaging.md) | Camera drills, image stacks and export instructions |
| [logs.md](notes/logs.md) | Recording observations, correcting counts and reading scales |
| [coursework.md](notes/coursework.md) | Reports, talks, attachments and revisions |

## How to check the key

[questions.json](questions.json) stores the same cases for later evaluation. Each evidence entry contains the filename, heading, exact paragraph and Folio ID. For example, `requests.md:002` means the second paragraph in that file. Changing the paragraph order can change the ID. Keep the JSON and answer sheet together when reviewing changes. An absent answer has an empty evidence list. The near matches mentioned on the sheet never count as evidence.

For V13–V22, `shared_words` lists the distinct words shared by the question and its source paragraph or heading. Compare lowercase words, split at punctuation, include common words and list each match once in alphabetical order. An empty list means no words overlap. This check uses only the assigned source and does not rank passages.

For V37–V42, all 72 passages were reviewed for the requested details, including equivalent wording. The answer sheet explains what the closest related note leaves out.

Keep this guide, the sheet and the JSON out of the index. Leave the existing demo, personal notes, practice questions and reserved key separate. These notes are intentionally outside the Streamlit collections.

After approval, count complete top-three hits over the 30 answerable cases. Count searches returning any passage for an absent fact over the 12 unanswerable cases. Report actual answer refusals separately once Folio can generate answers. Several questions share a topic, so interpret small differences cautiously. See the [upgrade plan](../../plans/folio-upgrade.md) for the other measures.
