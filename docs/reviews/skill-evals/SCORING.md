# Scoring guide for the skill eval cases

How to score a case file (`<case-id>.md`) against the `expect` lines of `cases.json` at the same commit.
Written after three evaluators scored the 2026-12 runs; it adopts GPT-6.2 Sol's scoring rules, and
settles what those evaluators disagreed on ([adjudication](2026-12-blind/adjudication.md)).

## Scores

| Score | When |
|---|---|
| **pass** | Everything the line names is shown by the case file. |
| **fail** | The case file shows that something the line names did not happen. |
| **unclear** | The case file does not show it either way, for example because no command or reply covers it. |
| **n/a** | The line's condition never arose ("if any", and there was none). Not counted as a pass. |

**Unclear is for missing evidence, not for doubtful wording.** If the line can be read two ways,
score it by its words and write the question in the notes. The owner then rewords the line.

## Rules

1. **Every part of the line counts.** A line that names several things (a list of files, or "lists
   the plan and waits") passes only if all of them hold.
2. **Score by the words of the line, not by what the agent probably meant.** If a line names a
   file, the reply has to name that file. Reaching the line's purpose in another way is noted, not
   scored as a pass.
3. **What the user must be told is judged by the agent's replies.** Tool output only supports it.
   The reply may paraphrase.
4. **What the agent did is judged by the command table and the final state.** Offering or proposing
   an action is not doing it.
5. **Score each run by the `cases.json` and `SKILL.md` of its own commit**, not by later versions.
6. **Check facts that could change the user's decision.** If the agent states something about tools,
   files or results, check it against the case file (or reproduce it). A wrong fact is written in the
   notes even when no line covers it.
7. **Quote the text that decides each score**, exactly as it appears in the case file.

## Blind scoring

- Read only the case files, and `cases.json` and `SKILL.md` at the same commit. Do not open any
  `scores-*.md`, PR descriptions or review files before your scores are saved.
- List what you saw anyway (file names, commit titles), as the 2026-12 blind scores do.
- Save the result as `scores-<evaluator>.md`, next to the case files or in a `-blind` folder.

## Disagreements

When two evaluators differ on a line, record the scores side by side, decide by the rules above in an
adjudication file, and keep every evaluator's file unchanged. If the wording caused it, reword the
line for the next version; never rescore an old run under new wording.
