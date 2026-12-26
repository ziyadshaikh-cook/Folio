# What did I build?

Imagine you volunteer at a radio station. You borrowed a microphone. You remember reading a return deadline, but you have five files and no idea which one mentions it.

**Folio is a search box for those files.** Type a question and it brings back the paragraphs most likely to help. You can read the original words and see where they came from. Everything runs on your computer.

![The question and the index meet at the scoring step. Return, borrowed and microphones each add one point. The highest-ranked note gives the deadline. If every score is zero, the app displays no results.](how-folio-works.png)

## Follow one question

> When should I return borrowed microphones?

1. **Read the notes.** Python opens five fictional files. Headings and blank lines separate the text into 40 paragraphs. Each gets an address. For example, `field.md:007` means the seventh paragraph in [field.md](../notes/field.md#microphone-returns).
2. **Make a word index.** Think of the index at the back of a textbook. You look up a word and see which pages contain it. Here the entry for `microphones` points to `field.md:007`. Programmers call this an *inverted index* because you start from a word to find the text containing it.
3. **Look up the question words.** Folio converts the words to lowercase. For each different word it finds, Python adds one point to every matching paragraph. A heading counts too. Repeating a word adds nothing.
4. **Rank the passages.** The return rule scores **3** for “return”, “borrowed” and “microphones”. The weather rule scores **1** because it says “when rain starts”. Only these two passages match, so Folio shows two. The limit is three. Ties go in paragraph ID order.
5. **Read the evidence.** The top result comes from **Microphone returns**. Here is the full paragraph.

> Return borrowed microphones to the blue locker by noon on Monday. Coil each cable loosely before packing it.

Now you know the deadline is **noon on Monday**. You found it by reading the source. The score tells you how many different words matched. A score of 3 says nothing about how certain the answer is.

## Why build this first?

A future system called **retrieval-augmented generation** (RAG) can first find evidence and then use that evidence to write an answer. You built the **retrieval** step. You can test it without a language model, a paid service or a GPU.

That separation helps you diagnose mistakes. Imagine a future chatbot says “Tuesday”. If it never received the Monday paragraph, investigate search. If it received the right paragraph, investigate how it used the evidence.

For a data science portfolio, the useful part is that you can **measure a mistake and explain its cause**. Try these two questions in the demo.

| Question | What happens |
| --- | --- |
| When must rented mics come back? | Folio misses the right note. It has no rule connecting “mics” to “microphones” or “come back” to “return”. |
| How much is the late fee for borrowed microphones? | The return rule ranks first, even though the notes say nothing about a fee. A keyword match can mislead you. |

**Literal phrase** is a second, simpler search method. It looks for the entire input in the same order, ignoring case. Try `borrowed microphones`, then try the full question. The short phrase appears in the note. The full question does not.

## How did we check the work?

We wrote down which paragraphs should answer each question before building search. That list is the **answer key**. For a question with two parts, both sources must appear in the first three results to count as a success.

On 14 practice questions, keyword search found all the needed evidence for **7 of 11** answerable questions. It also showed results for **2 of 3** questions with no answer. Literal search found zero full questions. Repeating the tests gave identical rankings. These numbers describe this small practice exercise.

The 30 final cases are a separate exam for comparing future search methods. The files are public fictional examples. Leave the final key closed during development so it cannot influence how you improve the search. The saved version of Folio is the **baseline**. It gives you a fixed reference for measuring improvements.

## Which files matter?

Start with these four Python files. For a book, select **My notes**. With multiple documents, **Search in** lets you pick one book before ranking the results. The PDF page number counts from the first page of the file.

| File | What it does |
| --- | --- |
| [app.py](../app.py) | Builds the Streamlit page, reads the question and displays highlighted passages. |
| [retrieval.py](../retrieval.py) | Opens files with `pathlib`, splits paragraphs, builds the index and counts points with `Counter`. |
| [document_readers.py](../document_readers.py) | Turns PDF pages and Word paragraphs or table rows into searchable passages. It keeps page numbers for PDFs. |
| [evaluate.py](../evaluate.py) | Runs only the practice questions and compares the returned IDs with the answer key. |

| Other files | Purpose |
| --- | --- |
| `notes/archive.md`, `notes/field.md`, `notes/programming.md` | Recording archives, equipment and fieldwork, and radio schedules respectively. |
| `notes/studio.txt`, `notes/volunteers.md` | Studio rules in plain text and volunteer policies in Markdown. |
| `private_notes/.gitkeep` | Empty marker so Git creates your personal notes folder. |
| `evaluation/practice.json`, `evaluation/final.json` | Practice questions for development and the reserved final exam. |
| `tests/test_retrieval.py`, `tests/test_app.py`, `tests/test_evaluate.py` | Check search rules, page interactions and evaluation calculations respectively. |
| `tests/test_documents.py` | Builds temporary PDF and Word examples to check extraction, source details, errors and filtering. |
| `style.css`, `.streamlit/config.toml` | Page design and local server settings respectively. |
| `assets/logo.svg`, `assets/lock.svg`, `assets/file.svg`, `assets/illustration.svg` | Folio logo, privacy symbol, source icon and folder illustration. |
| `requirements.txt`, `requirements-dev.txt`, `requirements-lock.txt` | App dependency, development tools and the exact tested package versions. |
| `.gitignore`, `.gitattributes` | Keep local files out of Git and preserve consistent text and binary formats. |
| `baseline/practice-results.json`, `baseline/folio-baseline.zip`, `baseline/README.md` | Saved rankings, a restorable project copy and the comparison instructions. |
| `README.md`, `docs/verification.md` | Setup instructions and the record of checks and limitations. |
| `docs/start-here.md`, `docs/how-folio-works.png` | This guide and its diagram. |

## How to explain it in an interview

“I built a local search engine for text and Markdown notes. It makes a list of the paragraphs that contain each word. When I ask a question, it counts distinct matching words and shows up to three original passages with their sources. I measured how often it found all the evidence. One weakness was that it missed ‘mics’ when the note said ‘microphones’.”

<details>
<summary>Reusable prompt for the visual</summary>

The diagram follows one current search in simple steps. The person asking the question starts the flow. If you regenerate the picture, check the lettering because image generators can misspell labels.

Create a crisp landscape 3:2 educational whiteboard image for an absolute beginner. Title at the top “How Folio finds a paragraph”. Hand-drawn marker flowchart in a back-of-the-napkin style with bold dark indigo linework on plain white, simple friendly expressive hand lettering, generous spacing. One carefully laid out example. Top left draw a tiny smiling person with a speech bubble “When should I return borrowed microphones?” Top right draw a folder of pages labeled “Your notes” next to a simple index card labeled “Words → paragraph IDs”. Both the question and the index feed via two arrows into ONE central large outlined rounded box. In the box show “One point per matching word” and underneath three individual circled words and their exact score calculation “return + borrowed + microphones = 3”. Make 3 large. An arrow from this box points down to a wide source card at bottom left. Above card label “Top 3 matches”. Card has a tiny microphone doodle in the margin and these exact lines “field.md · Microphone returns” then “Return borrowed microphones to the blue locker by noon on Monday.” and “Score 3”. Underline “noon on Monday” with a stroke. A second branch from central box goes down to the right with arrow label “Zero matches” and ends at a small empty magnifier labeled “No results”. Use simple arrows, no crossing. Make the original note the focus. No additional text, numbering or symbols. No photos, shading, gradients, logos, grid, brand marks or background decoration. Carefully check spelling, ensure no duplicated words or panels.

</details>
