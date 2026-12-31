# Folio V2 · 112 evaluations completed

The evaluation covered 56 questions in two modes.

**Normal search on 42 validation questions**

Folio gave 11 complete answers, one incomplete answer and 12 appropriate refusals. It refused 18 questions that the notes could answer.

## Example grades

The grade reflects the answer shown to the user. A refusal is correct only when the notes lack the requested information.

| Practice question | What the note says | What Folio showed | Grade |
|---|---|---|---|
| P04. Who can collect a meal voucher? | Overnight volunteers | Volunteers on the overnight shift | Correct |
| P01. When must microphones be returned? | By noon on Monday | “not in the notes” | Wrong refusal |
| P12. How much is the late fee? | No fee amount given | “not in the notes” | Correct refusal |

## Results

Each question ran twice. Normal search used Folio’s results. The second run supplied the reference passages directly when available. Compare the rows separately. Only normal search measures the full user experience.

| Question set | Complete | Incomplete | Wrong refusal | Correct refusal | Total |
|---|---:|---:|---:|---:|---:|
| [Practice · normal search](practice/scores.json) | 3 | 1 | 7 | 3 | 14 |
| Practice · supplied passages | 2 | 1 | 8 | 3 | 14 |
| [Validation · normal search](validation/scores.json) | 11 | 1 | 18 | 12 | 42 |
| Validation · supplied passages | 11 | 2 | 17 | 12 | 42 |

Of the 18 wrong refusals in normal validation, search missed the required passage once, ranking left evidence outside the top three 12 times, and citation checks withheld five drafts after the evidence reached the model. A withheld draft may itself contain errors.

## Two judgment calls

The rubric used here required both parts of a reference location. Another reviewer might accept the shorter descriptions.

- **P02** gives “behind the control room door” but omits the brass hooks.
- **V12** gives “room A16” but omits the science building.

Both answers received partial credit in both modes. Accepting the room number alone would raise complete answers for normal validation from 11 to 12 out of 30 answerable questions.

## Method

Qwen2.5 0.5B generated the responses in the [practice](keyword-practice/report.json) and [validation](keyword-validation/report.json) runs. A separate language model applied the [Folio rubric](../../../docs/v2-evaluation.md) to the displayed responses. Folio calculated the scores. The final dataset was excluded.
