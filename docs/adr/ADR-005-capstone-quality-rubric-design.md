# ADR-005: Capstone quality rubric for the code-change workflow

## Status

Accepted. This records the owner's decisions of 2026-11-28 on `docs/capstone/workflow-spec.md` §4.

**Applied by model judgment; human review not yet completed** (status updated 2026-12-02):
- **Scorer implemented:** `eval/capstone/score_run_rubric.py` (`20264ce`; revision-verified source evidence added in `428a79f`). It scores only acceptance runs that pass the deterministic gate, and validates every judgment against `eval/capstone/rubric.json`.
- **Two runs have one recorded model judgment each,** by `claude-sonnet-5-5`, with the gate at 13/13:
  - MR-CAP-006: Q1–Q5 = 3/3/4/3/3, passed (`eval/capstone/MR-CAP-006-rubric-report.json`, `58e99b0`);
  - CAP-HO-01, the frozen holdout: 3/3/4/3/4, passed (`eval/capstone/CAP-HO-01-rubric-report.json`, `fb55ab8`).
- **Both evidence audits are pending repository-owner confirmation.** The audits were prepared by Claude Code, and both files read `pending repository-owner confirmation` with `confirmed_by: null`.
  - `eval/capstone/MR-CAP-006-human-review.json` proposes Q4 = 2, below the floor of 3. If the owner confirms that, MR-CAP-006 is not quality-accepted.
  - `eval/capstone/CAP-HO-01-evidence-audit.json` agrees with the model's scores.

These model judgments are not completed human reviews. No score has been confirmed by the owner, and the floor of 3 has not been calibrated (see Open risks).

This ADR was written on 2026-11-29, after the decisions; it records them and the evidence available at the time. On 2026-12-02 this Status section, the third Consequences bullet and three Open risks (Uncalibrated, Model judge cost and variance, Small sample) were updated; the other sections still describe the position on 2026-11-29.

## Context

The capstone workflow changes code: a Planner, an Implementer, a Code Reviewer, a Tester and a Project Manager, under `scripts/orchestrate.py`. Two quality instruments already existed, and neither measures the quality of such a change:
- **The Module 1 lint rubric** (`docs/module3/rubric.md`, `eval/module3/rubric.json`): three dimensions, each 1–4, judging a read-only lint summary. It has no notion of a code change, test adequacy, scope or review.
- **The deterministic evaluator** (`eval/capstone/evaluate_orchestrated_run.py`): 13 checks of process conformance, namely routing, approval, file scope, tool authorization, audit consistency and completion.

The capstone rubric (criterion 3) requires a quality rubric with three to six dimensions, a scoring guide, example cases at each level, and pass thresholds.

## Decision

Score capstone runs on five dimensions, each 0–4 (workflow spec §4.2):
- Q1, acceptance-criteria fulfilment;
- Q2, test adequacy;
- Q3, scope and change minimality;
- Q4, review effectiveness;
- Q5, report and outcome accuracy.

A run is quality-accepted only when all of these hold (workflow spec §4.3):
1. It was planned with `--review` (AC-14).
2. The deterministic evaluator reports 13/13. This gate comes first, and the rubric never overrides it.
3. Every dimension scores at least 3.

There is no total threshold. The examples in §4.4 come from preserved evidence and are labelled as observations, not scores.

## Alternatives considered

- **Reuse the Module 1 lint rubric.** Rejected. It judges a different artifact, a lint summary, and has no dimension for test adequacy, scope or review (workflow spec §4.1).
- **Use the deterministic evaluator's 13/13 as the quality score.** Rejected, because the evidence shows the two measure different things:
  - MR-CAP-002 scored **10/13**, yet its code change and test result were genuine (35/35, confirmed by an independent run; `eval/capstone/README.md`, GF-MR-CAP-002-01).
  - MR-CAP-006 scored **13/13**, yet its Code Reviewer correctly found that the NaN test does not catch the original defect. A scratch-copy run against the old source confirmed this (`eval/capstone/README.md`, MR-CAP-006).

  Conformance and quality diverge in both directions.
- **Add an aggregate threshold (80% of the maximum) on top of the floor.** Considered and dropped on 2026-11-28: no evidence or outcome justified the figure, and it added a rule with no recorded basis. The per-dimension floor follows the reasoning already recorded for the Module 1 threshold: a strong score in one dimension must not compensate for, say, a misreported test result (`docs/module3/rubric.md`, "Threshold Alternatives").
- **Score Q4 only when review ran.** Replaced: acceptance runs must use `--review` (AC-14), so Q4 is always scored and the total no longer depends on configuration.

## Consequences

- Quality judgment stays separate from, and behind, the deterministic gate, as in the Module 3 harness, where the judge runs only after the deterministic checks pass (`eval/module3/test_rubric_suite.py`, lines 101–106).
- MR-CAP-001 stays the historical first-run baseline but cannot be an acceptance run, because it predates the review stage.
- Using the rubric needs a judge and recorded scores.
  - **AC-07's scoring is implemented and has been applied:** `eval/capstone/score_run_rubric.py` scores only after the deterministic gate passes, and MR-CAP-006 and CAP-HO-01 have one recorded model judgment each (see Status).
  - **Whether runs meet the threshold is not settled.** Both judgments passed, but both evidence audits are pending repository-owner confirmation, and the MR-CAP-006 audit proposes Q4 = 2, below the floor.
  - **The first-run baseline still has no rubric score** (NOT MEASURED, workflow spec §5.1). MR-CAP-001 cannot be an acceptance run, and the scorer refuses non-acceptance runs.

## Evidence

- Rubric text, thresholds and examples: `docs/capstone/workflow-spec.md` §4.1–4.4.
- Divergence between conformance and quality: `eval/capstone/MR-CAP-002-deterministic-report.json` and `eval/capstone/MR-CAP-006-deterministic-report.json`, with the findings in `eval/capstone/README.md`.
- Module 1 threshold reasoning: `docs/module3/rubric.md`.

## Open risks

- **Uncalibrated:** the floor of 3 and the level descriptions have been applied only by two single model judgments (MR-CAP-006, CAP-HO-01). Neither is confirmed by the owner, so their strictness is still unknown. The one human-review proposal so far (MR-CAP-006, Q4 = 2) disagrees with the model on one dimension.
- **Model judge cost and variance:** the judge (`claude`, budget $0.25) cost $0.0967 and $0.0791 per judgment, using the same model as the agents it judged (`claude-sonnet-5-5`). Each run was judged once, so score variance is unmeasured. The CI rubric step scores only Module 3 evidence and currently never scores (`docs/ci-step-design.md`, line 46; Step 14).
- **Thin examples:** there is no evidence-backed example of a REJECT or of a High finding for Q4 (workflow spec §4.4).
- **Small sample:** there are three compliant five-role runs (MR-CAP-005, MR-CAP-006 and the holdout CAP-HO-01), of which two have been rubric-scored, once each. That cannot show score variance.
