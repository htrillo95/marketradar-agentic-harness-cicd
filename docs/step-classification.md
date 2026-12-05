# Step Classification

This document is updated after every calibration cycle. Steps that cross the stability threshold are promoted to candidate status. A step that has been a candidate for more than two calibration cycles without meeting all four signals is reviewed for re-scoping.

Review schedule: weak candidates are reviewed monthly; steps that are not currently candidates are reviewed every 3 months; converted steps are re-evaluated when their stated review trigger occurs. Classifications are also reviewed after every calibration cycle.

## Step: JSON schema validation

- Status: Converted to deterministic (ADR-001, 2026-06-06).
- Stability: harness scores 14/16, 15/16, 14/16 across the last three calibration runs. Consistent.
- Repeatability: three runs on the same holdout input produced identical output.
- Specifiability: validate the output document against `schemas/handoff.json` and reject it if any required field is missing, null, or empty.
- Run rate: every workflow invocation.
- Preserved edge case: present-but-empty required fields are rejected by `scripts/validate_handoff_deterministic.py` and covered by `eval/test_deterministic_step.py`.
- Recommendation: converted.

## Step: Planner

- Recommendation: not a candidate. Needs judgment and synthesis to break a task into subtasks; output is not specifiable in advance.
- Next review: 2027-02-18.

## Step: Release note draft

- Recommendation: weak candidate. Output is prose that needs human review and is not yet repeatable across runs.
- Candidate since: 2026-06-04. Next review: 2026-12-18.

## Step: Path-based routing

- Recommendation: converted to deterministic sample (ADR-002). It uses explicit path rules with a default for unmatched paths.
- Preserved edge case: unmatched paths route to `implementer` instead of failing silently.

## Step: Dependency audit report

- Status: Converted to deterministic (ADR-003, 2026-11-17).
  - Only the report step was converted; the `dependency-auditor` agent still runs the four npm commands.
  - Measured against the agent on 2026-12-01.
  - ADR-003's formal acceptance is still pending the Module 4.3 integrated regression check.
- Why deterministic code suits this step:
  - It transforms structured npm JSON (`npm audit --json`, `npm outdated --json`) into a report with defined headings.
  - The inputs, the required output and the validation rules are all known in advance: npm error objects and invalid input are errors, never zero counts.
  - It needs no open-ended model judgment.
- Stability, measured on 2026-12-01. There are no harness calibration scores, and no historical pre-conversion measurement exists; the agent baseline is a reconstruction (ADR-003, "Measurement").
  - **The workflow and its tool boundary are stable.** In all three agent sessions the `dependency-auditor` made the same six tool calls (Read on both `package.json` files, then exactly the four approved npm commands), and the Bash hook authorized each of the four npm commands.
  - **The agent's report quality was not consistent.** Vulnerability totals and severities were correct every time. But the sessions listed 8, 9 and 9 of 12 tracker-api vulnerable packages and 12 of 19 for tracker-client, mostly because default Bash output truncation cut the middle of the `npm audit` output. All three summaries gave 14 outdated tracker-client packages instead of 15. Layout and coverage statements varied between sessions.
- Repeatability: the same inputs produce identical JSON and Markdown. Shown by tests, and measured on 2026-12-01: three runs on the same saved npm outputs gave byte-identical reports listing all 31 vulnerable and all 23 outdated packages.
- Measured comparison:
  - **Cost:** $0.054–$0.137 per agent run against $0 for the script.
  - **Report step:** the script takes 21.7–24.9 ms.
  - **End to end:** no consistent latency improvement is shown. The agent took 33.6–38.3 s, of which the CLI reported 29.6–30.2 s as model API time. The wrapper took 4.7 s and 40.2 s across two captures, dominated by npm.
  - Details and limitations: ADR-003, "Measurement". Evidence: `eval/capstone/evidence/criterion8-dependency-conversion/`, committed in `4b7845269e9ec81a26750f1b63409343d631e2e0`.
- Specifiability: the `## Output` section of `.claude/agents/dependency-auditor.md`.
- Run rate: on demand.
- Preserved edge cases: npm error objects, empty or invalid JSON and the npm v6 format are reported as errors, never as zero counts; `npm outdated` `{}` means none outdated; npm's own exit codes are ignored. Covered by `eval/test_deterministic_dependency_audit.py`.
- Run path: `bash scripts/run-dependency-audit.sh` (human-run) produces the inputs and runs the script; npm failures are reported as errors.
- Review trigger: re-evaluate the deterministic implementation if `npm audit --json` or `npm outdated --json` changes its output format.
- Recommendation: converted.

## Step: Advisory code review

- Recommendation: not a candidate. `marketradar-code-reviewer` in the `advisory-review` CI job makes open-ended judgments on code changes; it stays advisory.
- Next review: 2027-02-18.

## Step: Rubric judge

- Recommendation: not a candidate. The advisory rubric step in `eval-gate` is model-judged quality scoring by design; it stays advisory behind the deterministic pre-check.
- Next review: 2027-02-18.

## Step: Implementer

- Recommendation: not a candidate. Writes code from an approved plan.
- Next review: 2027-02-18.

## Step: Tester

- Recommendation: not a candidate as a whole. Test execution is already deterministic, but judging results against acceptance criteria needs reasoning.
- Next review: 2027-02-18.

## Step: Project manager

- Recommendation: weak candidate. The outcome rule (never complete if review or testing failed) is rule-based. The step's storage call matches the Module 4 server:
  - `.claude/agents/project-manager.md` uses `mcp__storage__write_entry` with `key` and `value`.
  - In the live run MR-CAP-006 the Project Manager wrote `task-outcome/MR-CAP-006` that way without error, and the orchestrator read it back (`eval/capstone/evidence/MR-CAP-006-20261128T204608Z/`).

  The earlier statement that this step's storage calls did not match the Module 4 server (policy gap D2) no longer applies to this agent. D2's own status is recorded in `docs/governance-policy.md`.
- Next review: 2026-12-18.

## Step: Dependency audit command execution

- Recommendation: retained. The `dependency-auditor` agent runs four fixed commands, and `scripts/run-dependency-audit.sh` runs them for the report path; the agent remains the governed fallback because the policy and its tests require the role.
- Next review: 2027-02-18.

## Step: Capstone orchestration pipeline steps (`scripts/orchestrate.py`)

- Description: the governed change pipeline used for MR-CAP-001 to MR-CAP-006 and CAP-HO-01. Diagram: `docs/orchestration-diagram.md`. Exact behaviour: `docs/capstone/workflow-spec.md` §2.3 and §2.6.
- Classification:

  | Step | Type | Rationale |
  |---|---|---|
  | Planner, Implementer, Code Reviewer | Agent | Planning a change, writing code and judging a diff need reasoning over the repository; the output cannot be specified in advance. See the Planner, Implementer and Advisory code review entries above. |
  | Tester | Agent, around deterministic execution | Running the tests is one fixed command. Reading the output against the acceptance criteria and reporting PASS or FAIL with evidence is left to the agent (see the Tester entry above). The orchestrator re-checks the result deterministically. |
  | Project Manager outcome record | Agent | Writes the outcome record through storage. See the Project Manager task-outcome entry below: a weak candidate, not converted. |
  | Plan file parsing (`parse_plan_files()`) | Deterministic | Fixed rule: only the path leading each `### Files` list item is approved. Built as code from the start; it was corrected after MR-CAP-005 recorded an explanatory path. |
  | Plan hash and approval binding (`cmd_approve()`, `check_approval()`) | Deterministic | Exact comparison of the SHA-256, file list, review flag and cost limits; there is no judgment to make. |
  | File-scope check (`snapshot()`, `changed_files()`) | Deterministic | Hash comparison of repository files before and after each role, against the approved list. |
  | Review verdict parsing (`parse_review_verdict()`) | Deterministic | Fixed rule: any `Severity: High` finding, an explicit REJECT or no readable verdict means REJECT (fails closed). |
  | Test result parsing (`parse_test_result()`) | Deterministic | FAIL unless `### Result` clearly says PASS (fails closed). |
  | Tester command check (`tester_command_check()`) and Bash hook (`scripts/enforce_bash_scope.py`) | Deterministic | Exact string comparison with the one authorized command (governance D18). |
  | Test containment (`scripts/contained_test_shell.py`, `containment_check()`) | Deterministic | Privilege drop, environment allow-list, credential and network probes, and an audit record. The orchestrator requires that record. |
  | Cost budgets (`run_role()`, `_incomplete()`) | Deterministic | Arithmetic over recorded `total_cost_usd` and the CLI's `error_max_budget_usd` status. |
  | Outcome read-back (`verify_outcome_record()`) | Deterministic | Reads the stored record through the storage server as `orchestrator`. |
  | Post-run evaluation (`eval/capstone/evaluate_orchestrated_run.py`) | Deterministic | 13 checks on the run directory; no model call. |
  | Rubric scoring gates and source verification (`eval/capstone/score_run_rubric.py`) | Deterministic | Fixed rules, applied in order and failing closed: (1) scores only an acceptance run (`review_required: true`); (2) refuses unless the post-run evaluator passes every check; (3) builds the evidence bundle; (4) with `--base-revision`/`--source-revision`, accepts source evidence only if replaying the Implementer's recorded edits on the base commit reproduces the source commit byte for byte (`verify_source()`); (5) rejects a judgment unless it has exactly one integer score from 0 to 4 per dimension, with a justification and an evidence key; (6) passes the run only if every dimension scores at least 3. None of this needs judgment. |
  | Q1–Q5 quality judgment (`ClaudeJudge` in `score_run_rubric.py`) | Agent (model) | Whether the acceptance criteria are met, the tests are adequate, the scope is minimal, the review was effective and the reports are accurate needs reasoning over the evidence bundle; it can't be reduced to fixed rules. One tool-less `claude -p` session (`--tools ""`, `--strict-mcp-config`, `--max-budget-usd`). Its output counts only after the deterministic validation above. The `response-file` judge puts a human score through the same validation. |
  | Evidence audit and owner confirmation | Human-reviewed | Checking a judgment's factual claims against the evidence, and accepting or changing its scores, is a decision for the repository owner, not a model. For MR-CAP-006 and CAP-HO-01 the audits (`eval/capstone/MR-CAP-006-human-review.json`, `eval/capstone/CAP-HO-01-evidence-audit.json`) were prepared by Claude Code. The repository owner confirmed both on 2026-12-05 (`confirmed_by: "Hector Trillo"`): MR-CAP-006 changed to Q4 = 2 (fails the floor), and CAP-HO-01 kept as judged (passes). |
  | Plan approval | Human | Required by policy before any file changes (`CLAUDE.md`, "Human Checkpoints"). Agents are denied recording it (`scripts/enforce_approval_gate.py`). |
  | Escalation review and merge | Human | An escalated run stops for a person. The pipeline never commits. |
- Evidence: seven preserved live runs (MR-CAP-001 to MR-CAP-006 and the holdout CAP-HO-01, `eval/capstone/evidence/`). Deterministic tests for every deterministic step are in `eval/test_orchestration.py`, `eval/test_orchestrated_run_evaluator.py` and `eval/test_capstone_rubric_scorer.py`.
- Note: these deterministic steps were written as code from the start, not converted from an agent. They are therefore not conversions in the sense of ADR-001 to ADR-004, and have no before/after measurements.
- Recommendation: classification recorded; no conversion candidate identified.
- Next review: 2027-02-18.

## Step: Project Manager task-outcome reporting (Module 4.3 Exercise 1)

- Description: the final step of the full orchestration path (Planner -> Implementer -> Code Reviewer -> Tester -> Project Manager; `docs/module3/holdout-task-set.md` line 23, HO-02). It receives the task identifier, implementation summary, code review outcome, test results and requested final status as free text from the Orchestrator, decides the task outcome, and returns `### Task Outcome`, `### Evidence`, `### Storage Record` and `### Blockers` (`.claude/agents/project-manager.md` lines 14–17, 28, 30–53). This entry covers the outcome decision and report only, not the storage write.
- Stability: insufficient evidence. Zero recorded runs: in HO-02, the only holdout that routes to this step, "The Project Manager never ran" (`docs/module3/calibration-log.md` line 308).
- Repeatability: insufficient evidence. No repeated runs exist.
- Specifiability: partial. The completion rule ("Never mark a task complete if review or testing failed", `.claude/agents/project-manager.md` line 17) and the output headings (lines 43–53) are defined, but interpreting free-text evidence ("Determine the task outcome from the evidence", line 16) and detecting contradictory evidence (line 28) require judgment.
- Run rate: low. Zero recorded executions; HO-02 is the only holdout whose path reaches this step, and that run stopped at the human-approval checkpoint (`docs/module3/calibration-log.md` lines 305–308).
- Known agent judgment / edge-case input: HO-05. Both code reviewers returned `VERDICT: APPROVE with conditions` with different conditions, and the final report withheld approval and deferred to the human (`docs/module3/calibration-log.md` lines 316 and 318). This is a recorded workflow edge case: a review outcome that is neither a pass nor a fail. There is no evidence that the Project Manager agent itself handled it; HO-05's path does not include the Project Manager, and no Project Manager transcript exists.
- Recommendation: weak candidate.
- Explanation: the core decision is a fixed rule with defined output headings, so part of the step could be expressed as code. But there is no stability or repeatability evidence, because the step has never run in any recorded log or harness result. Its inputs are free text, so mapping a result such as HO-05's "approve with conditions" to complete or not complete still needs judgment. Until the step has recorded runs and structured inputs, the evidence does not support a strong-candidate rating.

### Test plan (proposed, not implemented)

Unit tests for a future deterministic replacement, following ADR-004's ordered decision rules (`docs/adr/ADR-004-project-manager-task-outcome-deterministic-conversion.md`, Decision). Inputs are the structured verdicts ADR-004 requires as a prerequisite. Unless a test says otherwise, the task identifier and requested final status are present. None of these tests exist yet.

1. Normal success.
   - Input: review `APPROVE`, test `PASS`, task identifier present, requested final status `COMPLETE`.
   - Expected output: `COMPLETE` (rule 4), with no blockers.
   - Purpose: confirms the only path to completion.
2. Review failure.
   - Input: review `REJECT`, test `PASS`.
   - Expected output: `NOT COMPLETE` (rule 2), with the rejection listed under `### Blockers`.
   - Purpose: enforces "Never mark a task complete if review or testing failed" (`.claude/agents/project-manager.md` line 17).
3. HO-05 edge case.
   - Input: two review verdicts, both `CONDITIONAL`, with different conditions; test `PASS`.
   - Expected output: `HUMAN ESCALATION` (rule 1, contradictory inputs), with no complete or not-complete decision.
   - Purpose: reproduces the recorded HO-05 outcome (`docs/module3/calibration-log.md` lines 316–318) and checks that conflicting conditional approvals are never auto-decided.
4. Missing or unverified test result.
   - Input: review `APPROVE` with the test result missing (rule 1), and separately review `APPROVE` with test `NOT_VERIFIED` (rule 3).
   - Expected output: `HUMAN ESCALATION` in both cases.
   - Purpose: checks that an absent or unverified test result never produces `COMPLETE`.
5. Rule precedence.
   - Input: review `REJECT`, test `NOT_VERIFIED`; and review `CONDITIONAL`, test `FAIL`.
   - Expected output: `NOT COMPLETE` (rule 2) in both cases.
   - Purpose: confirms that a failure (rule 2) takes precedence over rule-3 escalation for `CONDITIONAL` or `NOT_VERIFIED` outcomes, as ADR-004's first-match ordering requires.
6. Requested status mismatch.
   - Input: review `REJECT`, test `PASS`, requested final status `COMPLETE`.
   - Expected output: `NOT COMPLETE` (rule 2), with the mismatch reported under `### Blockers` (ADR-004's requested-status paragraph).
   - Purpose: confirms that the requested status does not change the decision.
7. Contradiction before failure.
   - Input: two review verdicts that differ, one `REJECT` and one `APPROVE`; test `PASS`.
   - Expected output: `HUMAN ESCALATION` (rule 1), not `NOT COMPLETE`.
   - Purpose: confirms that rule 1 escalation for contradictory inputs takes precedence over rule 2.

### Measurement plan (proposed, no measurements exist)

No Project Manager baseline exists: the agent has never run in a recorded log or harness result (`docs/module3/calibration-log.md` line 308). Baseline measurements of the agent must be collected first, on the same structured inputs later given to the replacement, before any before-and-after comparison can be made. No figures or savings are stated here.

Evidence to record for both the agent (before) and the replacement (after):

- Execution latency: wall-clock time per decision over repeated runs.
- Token usage and inference cost: agent tokens and cost per run from the transcript's `result` usage fields; the replacement is expected to use no model, which must be confirmed rather than assumed.
- Predictability: repeated runs on identical inputs, recording whether the outcome and report are identical each time.
- Audit clarity and traceability: whether each decision can be traced to the input verdicts and the rule that fired, and whether escalations and blockers are recorded.
- Quality and harness results: agreement between agent and replacement outcomes on the same inputs, including passing, failing and ambiguous cases, plus any deterministic harness checks and policy-suite results.

Rubric dimensions that may become not applicable: the Module 3 rubric (`eval/module3/rubric.json`) defines Lint Result Accuracy, Error and Warning Coverage, and Recommendation Quality, and HO-02 lists all three (`docs/module3/holdout-task-set.md` line 29). With structured, templated output, Recommendation Quality and the prose-coverage part of Error and Warning Coverage may not apply; they should be recorded as not applicable rather than as failures. Outcome accuracy remains measurable.

### Rollback plan (proposed)

If the conversion proceeds, it should land as one focused commit containing only:

- Deterministic replacement: the decision script, its unit tests (the test plan above) and any input schema for the structured verdicts.
- Orchestrator instructions: the `CLAUDE.md` changes that make the Orchestrator pass structured verdicts and call the replacement.
- Routing and tool grants: the `docs/routing-and-tool-grant-map.md` entry for the Project Manager.
- Governance policy: the `docs/governance-policy.md` conversion-history bullet and changelog entry.
- Agent artifacts: the modified `.claude/agents/project-manager.md`, which would no longer decide the outcome; its storage-write instructions stay unchanged.
- CI integration: adding the new test file to the gating `eval-gate` deterministic step in `.github/workflows/ci.yml` and to `DETERMINISTIC_EVAL_FILES` in `eval/test_policy.py`.
- Records: ADR-004's status change and this entry's classification change.

Reverting that single commit restores the previous agent-based behaviour, the earlier Orchestrator instructions, grants, policy text and CI configuration, and ADR-004's Proposed status, without touching unrelated work.

The MCP storage write (`mcp__storage__write_entry`) stays outside this commit and outside the conversion scope. It remains with the agent or the Orchestrator and is still blocked by policy gap D2, so a revert does not affect it.
