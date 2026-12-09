# Skill evals, skill 0.1.5 with eqk 0.1.1 (R-12, G-8)

`eqk revert` and rule 6 of the skill changed, so the two cases that use `revert` were run **once**
each on 2026-12-04. The other four were not rerun; their last run is
[skill 0.1.4](../2026-12-skill-0.1.4/README.md). Method, harness and limitations are those of the
[first run](../2026-12/README.md), with eqk 0.1.1 from this branch.

- **Fixture change:** unsafe-quality-dir-stops is now adopted with `python-data`
  (`UNSAFE_PROFILE=python-data`, harness at commit `60fd6ce`), so there is also a file inside the repository (`ruff.toml`).
- `<case-id>.md` (2): transcript, commands, final state. **No scores.**
- [scores-claude-code.md](scores-claude-code.md): evaluator 1's scores; score blind before opening it.
