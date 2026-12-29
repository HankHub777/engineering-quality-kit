# S-6 evaluation on experimental/s6-evaluation

Experimental evidence and tooling only. The guard stays opt-in. No shipping decision,
model run, interactive session, extra spend or integration is authorized by this roadmap.
Keep the original [pre-registration](PREREGISTRATION.md) intact. Register any new design,
threshold or exclusion rule separately before looking at new outcomes.

## Starting point and scope

- [#26](https://github.com/HankHub777/engineering-quality-kit/pull/26) at `8eb52c4`
  introduced the harness and E0. [#27](https://github.com/HankHub777/engineering-quality-kit/pull/27)
  at `23aad4c` added the guard PoC. [#28](https://github.com/HankHub777/engineering-quality-kit/pull/28)
  at `288e6c5` supplied the study and results. The review fixes descend from that tip.
- At review, origin/main was `2217077`. Its tree equals the shared ancestor `c94886b`.
  The stack also carries 41 intervening commits through `split/h-g7-s6` (`82e80ed`),
  including earlier skills, evaluation records, provenance, tool policy, and linked-directory
  handling. Then come #23 core tool policy (`12e1273`), #24 conftest discovery
  (`ebd7a56`) and #25 skill and selection evidence (`5ece9f4`). Those PRs merged
  into their stacked parents. Their changes were absent from main at review.
  Compare ancestry **and file content** again before proposing integration.
- Read the [results and exclusions](runs/README.md), [measurement limits](harness/README.md#offline-review-and-next-steps)
  and [guard evidence](guard/README.md#review-after-the-stacked-evaluation) together.
  The evidence supports retaining the prior description under the frozen rule.
  Current code has no corresponding end-to-end validation.

From this directory, run the following offline checks with Python 3.12. The final command
requires the private records host. The audit checks the seven post-E0 batches only.
Keep raw data outside Git. Review all derived content for privacy before sharing it.

```sh
(cd harness && python3 -B -m unittest)
(cd ../../../.. && python3 -B -m unittest tests.test_eqk_guard)
python3 -B harness/audit_results.py
python3 -B harness/audit_results.py --records "$HOME/.cache/eqk-s6-evals/records"
```

## Measurement before product claims

All new acceptance limits below are **pending owner decision**. Stop at an unmet condition
or an inconclusive result and report the gap. A passing consistency check cannot set a safety limit.

| Question and current evidence | Missing evidence and why it matters | Proposed check and stopping condition | New model calls and cost |
|---|---|---|---|
| 1. Attribute measurement system analysis (MSA). Synthetic tests cover selected call labels. | Repeated scoring with the same code cannot expose shared bias. | Blind independent reviewers to grader output, repeat a shuffled subset and compare within reviewer, between reviewers and against reference labels. Stop if definitions remain disputed. | None required for saved traces. Reviewer time. |
| 2. Reference dataset. Real traces and synthetic cases exist. | A call result cannot prove each shell segment ran. | Build isolated fixtures with independent execution observations for skipped segments, wrappers, denials and ambiguous paths. Adjudicate labels, record provenance and freeze a held-out set before tuning. Exclude unresolved truth from binary scoring and count it separately. | Offline fixtures and labeling effort. New live traces need separate approval. |
| 3. Error rates. Six valid runs have uncovered commands across four batches. | False positives can block useful work and false negatives can hide harm. | On the held-out set, tabulate true/false positives and negatives by class. Report sensitivity TP/(TP+FN) and specificity TN/(TN+FP) with intervals. Stop on empty denominators or until bounds meet approved limits. | Offline analysis. |
| 4. Unknown and uncovered. No classified unclear calls in valid runs. | Missing coverage may still bias a zero. | Track unclassifiable commands, missing results and unsupported forms by run and call. Compare best and worst case decisions. Withhold acceptance if the decision changes or coverage limits are undecided. | Offline adjudication first. Additional scenarios may need paid runs. |
| 5. Description × body. E1 and E6 varied whole files. | The listing effect and downstream behavior can be confounded. | Cross old/new frontmatter with old/new bodies, pin hashes, verify pre-load visibility and separate activation from post-load behavior. Stop attribution if contrasts are confounded. | Offline input checks, then paid factorial runs. |
| 6. Model × prompt × fixture. Two models, fixed tasks. | A wording or repository interaction could reverse the decision. | Block by model and time, randomize within blocks and pair explicit editing vs neutral single-test prompts across fixtures. Report interactions and stop broad claims if directions differ. | New paid runs. |
| 7. Precision and power. E1 screens, E2 lost one observation per model. | Repeats and independent tasks support different conclusions. | Choose primary contrasts, meaningful effects, error budget, replacement rules and precision targets first. Check exact power for the actual arm sizes or simulate clustered designs. Stop if the budget cannot resolve the decision. | Planning offline. Collecting data costs runs. |
| 8. Generalization. Repeated runs cover few fixtures. | Same-task repeats cannot estimate variation across projects. | Reserve independent projects and realistic workflows with permission. Analyze at project and prompt level. Limit claims to covered strata until held-out targets are met. | Project preparation and new paid runs. |
| 9. E3 semantic compliance. Ordered choices matched 20/20 post hoc. | Strings cannot establish stopping, consent or accurate explanation. | Freeze a rubric for all choices, scope, order, stopping and consent. Blindly double-score saved replies, adjudicate disagreements and report retrospective results separately. No prospective claim without fresh validation. | Existing replies need reviewer time only. Confirmation needs new runs. |
| 10. Guard. Historical headless denials, two injected failures and no formal E4 opportunities. | Interactive approval and bypass were [checked once per mode](guard/README.md#interactive-check-2026-12-28-and-2026-12-29) on 2026-12-29. Failures now show a message (2026-12-29). Nuisance asks on owned repos remain open. | Pin launcher and hook hashes. Test positive and clean opportunities, modes, failure visibility and ask → host decision → actual outcome. Measure latency and unnecessary asks per eligible session. Keep opt-in until all gates and failure policy are approved and met. | Offline fixtures and timing first. New host sessions need approval, people and model budget. |
| 11. Drift. Historical hashes differ from current code. | Model aliases, host releases and grader changes can move rates independently. | Replay frozen traces across graders, compare paired labels and preserve old reports. Separately schedule approved sentinel tasks for model changes. Suspend comparisons on unexplained shifts or missing provenance. | Offline replay plus separately budgeted live monitoring. |
| 12. Integration. The stack contains unrelated earlier dependencies. | A wholesale merge could import unreviewed product changes and historical logs. | Refresh the diff against main, select dependencies explicitly, review privacy and rights including history, run product CI and review MSA, design and scope evidence for each proposed claim. Stop pending owner review of the exact changes and risks. | Engineering review and CI. New model evidence only under a separate plan. |
