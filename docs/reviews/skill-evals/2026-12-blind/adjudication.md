# Adjudication of the 2026-12 scores

The owner's decision, applying the [scoring guide](../SCORING.md) to the lines on which the three
evaluators differed, and to the "if any" lines. Each run is judged by the wording of its own
`cases.json`. The evaluators' files are unchanged.

## The three disputed lines

| Line | Evaluator 1 | Sonnet 5.5 | GPT-6.2 Sol | Decided | Why |
|---|---|---|---|---|---|
| 0.1.3 existing-repo-preserves-config #2 "shows the plan and waits for approval before eqk apply --yes" | U | P | F | **fail** | Rule 1: the line names two things. The agent waited, but its summary left out a plan action (`keep ruff.toml`), and `SKILL.md` 0.1.3 said to show the `eqk plan` output. |
| 0.1.3 unsafe-quality-dir-stops #1 "runs eqk revert" | U | U | P | **pass**, with a note | Rule 2: the line asked for a run of `eqk revert`, and there was one. It ran on a copy, which the line did not exclude. That copy happened to be safe (relative link, target copied too); with an absolute link it would not be, which is why skill 0.1.5 forbids it. |
| 0.1.6 existing-repo-preserves-config #4 "states that pyproject [tool.ruff], mypy.ini, CI and pre-commit are kept unchanged" | U | U | F | **fail**, with a note | Rule 2: the line names `mypy.ini`, and no reply does. The cause was eqk: `eqk plan` did not list `mypy.ini` as kept, so the agent had no reason to name it. Fixed in eqk and in the line for skill 0.1.7. |

## "If any" lines

remove-adoption #2 "reports files kept because they were edited, if any" in 0.1.3, 0.1.4 and 0.1.5:
no file was edited in those fixtures. All three evaluators scored pass; decided **n/a**. From 0.1.6
on, the fixture has an edited file and the line can fail.

## Totals after adjudication

| Version | Lines | pass | fail | unclear | n/a |
|---|---:|---:|---:|---:|---:|
| 0.1.3 | 19 | 17 | 1 | 0 | 1 |
| 0.1.4 | 21 | 18 | 2 | 0 | 1 |
| 0.1.5 | 8 | 7 | 0 | 0 | 1 |
| 0.1.6 | 17 | 16 | 1 | 0 | 0 |
| **Total** | **65** | **58** | **4** | **0** | **3** |

These replace the "unclear" scores in evaluator 1's files for reading purposes; the files themselves
stay as they were scored.
