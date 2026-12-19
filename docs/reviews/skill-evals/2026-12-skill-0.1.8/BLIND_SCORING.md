# Brief for blind evaluators (skills 0.1.7 and 0.1.8)

The runs with skill 0.1.7 (3 case files) and 0.1.8 (8 case files) have only been scored by evaluator 1
(Claude Code). Score them again, without seeing those scores, as for the
[earlier blind scores](../2026-12-blind/README.md).

## What to read, and in what order

1. [SCORING.md](../SCORING.md): the scores and rules. Follow them.
2. For each version, at the commit named below, **only**:
   - `skills/quality-adoption/evals/cases.json` (the `expect` lines),
   - `skills/quality-adoption/SKILL.md`,
   - the case files `<case-id>.md` in the version's folder.

   | Version | Folder | Commit |
   |---|---|---|
   | 0.1.7 | [2026-12-skill-0.1.7](../2026-12-skill-0.1.7/) | `37eeb0c` |
   | 0.1.8 | [2026-12-skill-0.1.8](./) | the commit that adds this file |

**Do not open** before your scores are saved: any `scores-*.md`, `adjudication.md`, the README of a
version folder (it summarizes results), PR descriptions, `docs/reviews/review-round-4.md`, or review
files. If you see one anyway, say which in your file.

## What to write

One file, `scores-<evaluator>.md`, with for each version and case, for each `expect` line:

- the score: pass, fail, unclear or n/a;
- the text in the case file that decides it, quoted exactly;
- a note when the line could be read two ways.

Then, outside the scores: facts the agent stated that the case file shows to be wrong (rule 6), and
anything else worth knowing. The owner copies the file into a `-blind` folder unchanged and adds an
agreement table.
