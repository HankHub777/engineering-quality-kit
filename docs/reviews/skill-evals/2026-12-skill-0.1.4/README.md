# Skill evals, skill 0.1.4 (rerun after S-1 to S-4)

All six cases in [cases.json](../../../../skills/quality-adoption/evals/cases.json) (skill 0.1.4) were
run **once** on 2026-12-04, after the owner's decisions on S-1 to S-4. No case was repeated to get a
better result. Method, harness, how to read the tables and limitations are those of the
[0.1.3 run](../2026-12/README.md): same model (`claude-opus-5-5`), Claude Code 2.1.334, the same eqk
and tool versions, one turn per case.

- `<case-id>.md` (6): transcript, commands with exit codes, final state. **No scores.**
- [scores-claude-code.md](scores-claude-code.md): evaluator 1's scores; score blind before opening it.

The `expect` lines changed with the skill (19 before, 21 now), so the totals of the two runs are not
directly comparable.
