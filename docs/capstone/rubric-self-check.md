# MarketRadar Capstone: Rubric Self-Check

- **Rubric:** official Agentic Engineer Capstone rubric, 13 criteria, 52 points. To pass, every criterion must reach Proficient (3).
- **Repository assessment:** commit `a84eba0`, branch `capstone/submission-package`, 2026-12-06. Presentation evidence updated on 2026-12-20.
- **Method:** each criterion is checked against its exact Level 3 requirements, using the evidence in this repository. No new runs were made for this self-check.
- **Prepared by:** Claude Code, at the repository owner's request; draft approved with corrections by the owner on 2026-12-06. The December 20 update reassesses C11–C13 from the exported walkthrough and presentation. C1–C10 carry forward from the repository assessment. Scores are self-assessed.

### Evidence labels

| Label | Meaning |
|---|---|
| **Demonstrated** | Preserved live-run or host evidence in this repository (transcripts, `run.json`, `events.jsonl`, audit logs, evaluator reports, host-check JSON, timed logs) |
| **Automated tests** | Deterministic or fake-binary tests, run in CI or locally; no live run behind them |
| **Owner-reported** | Stated by the repository owner; cannot be checked from this repository |
| **Documented only** | Written policy or design with no execution evidence |
| **Not demonstrated** | Required or claimed, but no evidence exists |

## Score summary

| # | Criterion | Proposed score | Meets Level 3? |
|---|---|---|---|
| 1 | Workflow Scoping | 3 | Yes |
| 2 | Sandboxed Environment | 3 | Yes |
| 3 | Quality Spec & Baseline | 3 | Yes, with limitations noted |
| 4 | Agents, Skills & Memory | 3 | Yes, with limitations noted |
| 5 | Orchestration & MCP Tools | 3 | Yes |
| 6 | Evaluation & Calibration | 3 | Yes |
| 7 | Governance, Security & CI/CD | 3 | Yes |
| 8 | Right-Tool Decisions & ADRs | 3 | Yes, with limitations noted |
| 9 | Production Integration & Tool-Evolution Drill | 3 | Yes |
| 10 | Iteration Narrative & Impact | 3 | Yes |
| 11 | Stakeholder Communication | 2 | One-pager and 7:08 walkthrough present. Sampled footage exposes a local file path and machine name. |
| 12 | Clarity & Flow | 3 (proposed) | Presentation sequence and recorded examples support Level 3. |
| 13 | Design | 3 (proposed) | Presentation contains a workflow diagram, decision tables, and measured impact visuals. |
| | **Proposed total** | **38 / 52** | C11 is below Level 3 because the reviewed footage exposes local identifiers and the full submission was outside the sanitization review. |

---

## Criterion 1: Workflow Scoping (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| A real or representative workflow where agents can improve quality, cycle time or review burden | **Demonstrated** | Seven live runs on the real `tracker-api` codebase (`eval/capstone/evidence/`); `docs/capstone/workflow-spec.md` §1.1 |
| Stakeholder, trigger, inputs and outputs | Defined | `workflow-spec.md` §1.2; the trigger, inputs and outputs are verified against `scripts/orchestrate.py` |
| Acceptance criteria | Defined (AC-01 to AC-14) | `workflow-spec.md` §3 |
| Failure modes | Defined | `workflow-spec.md` §2.6 (escalation conditions) and §8 (G1–G18) |
| Demo requirements | Defined (D-1 to D-9) | `workflow-spec.md` §1.5 |
| Choice justified against an alternative, with a concrete reason | Argued, not measured | `workflow-spec.md` §1.4: a single agent with deterministic gates, rejected because it would merge every role's tool grants, as MR-CAP-002 to MR-CAP-004 show |
| Module 1–4 artifact gaps identified | Defined | `workflow-spec.md` §1.6 |

**Limitations**
- The stakeholder framing in §1.2 is still labelled PROPOSED. The §8 "Decisions" list records it as resolved, "pending owner approval of this revision".
- The artifact-gap list (§1.6) was written on 2026-11-28, after MR-CAP-001 to MR-CAP-005 had run. It was not written strictly "before work begins".
- Baseline pain (time, error rate, backlog, cost) is NOT MEASURED (§1.2, G12), which rules out Level 4.

## Criterion 2: Sandboxed Environment (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| Containerized harness with explicit filesystem, network and credential boundaries | **Demonstrated** on the Docker host: 17 of 17 required checks. For the contained test user, external network access and Docker's DNS resolver (`127.0.0.11`) are **blocked** (`tests_network_blocked`, `tests_external_network_blocked`, `tests_dns_blocked`). Loopback (`127.0.0.0/8`, `::1`) is **deliberately permitted** (`tests_loopback_permitted`) so that tests can start a local server. | `docs/capstone/host-evidence/marketradar-e6-host-verification.json` (`1d3b3d5`); `docs/capstone/execution-boundary-verification.md`; `scripts/run-orchestration.sh`; `scripts/orchestration-entrypoint.sh` |
| Boundaries in force during a live run | **Demonstrated** in MR-CAP-006 and CAP-HO-01: tests ran as uid 65534 with external network blocked and no readable credential path | each run's `hook-audit/test-containment-log.jsonl` |
| Parallel-session isolation documented | Documented | `README.md`, "Parallel sessions" |
| A stranger can fork and run the system in under 15 minutes from the README | **Demonstrated** (free path): 414 s, exit 0, uncached build | `docs/capstone/host-evidence/fresh-clone/` (`attempt-1.log`, `attempt-2.log`, `benchmark.sh`); `README.md`, "Capstone Quickstart" |

**Limitations**
- **The timing was taken by the owner on one machine:** Apple M2, 16 GB RAM, macOS 15.6.1, Docker 29.6.2, at `99ccdf5`, before the quickstart moved to `main`. It was not repeated on `main`.
- **The paid path was not timed.** No fresh clone has been taken through to a new live orchestrated run (AC-10 is partly verified).
- **Parallel-session isolation is documented, not demonstrated.** Separate checkouts or worktrees are listed as future work (`docs/capstone/architecture.md` §11).
- **The network restriction applies to the contained test user only.** The Claude Code processes themselves are not network-restricted (E-3), and permitted loopback traffic is not filtered further.
- **The first loopback-blocking failure is owner-reported.** Its output was not preserved (`docs/capstone/impact-report.md` §5).

## Criterion 3: Quality Spec & Baseline (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| A complete PRD naming triggers, decision events, actions and acceptance criteria | Defined | `workflow-spec.md` §1.2 (trigger), §2.1–2.6 (sequence, actions, human checkpoints, outcome and escalation events), §3 (AC-01 to AC-14) |
| A rubric with 3–6 dimensions, a scoring guide, examples at each level, and pass thresholds | Defined: 5 dimensions (Q1–Q5), each with a 0–4 example table, and a minimum of 3 per dimension | `workflow-spec.md` §4.2–4.3; `eval/capstone/rubric.json`; ADR-005 |
| Baseline covering quality, review latency, cycle time and cost per run | **Demonstrated** for MR-CAP-001 | `workflow-spec.md` §5. Quality: 4 of 4 task criteria, evaluator 13/13, 27/27 tests. Review latency: human approval 30 min 04 s. Cycle time: 31 min 54 s end to end; 98,018 ms of agent time. Cost: $0.8473 and 255,042 tokens. All recomputed from `eval/capstone/evidence/MR-CAP-001-20261123T200956Z/`. |

**Limitations**
- **The baseline's quality measure is a proxy.** The capstone rubric did not exist when MR-CAP-001 ran, and that run has never been rubric-scored (§5.1).
- **The baseline's review latency is human approval latency only.** MR-CAP-001 had no Code Reviewer stage (§5.2).
- **Baseline n = 1.**
- **The pass threshold is accepted but not calibrated** (G4). It has been applied to two owner-confirmed runs: CAP-HO-01 passes; MR-CAP-006 fails on Q4.
- **The §4.4 examples predate rubric scoring and illustrate Q4 only partly.**
  - They cite MR-CAP-002 to MR-CAP-005, where every Reviewer returned APPROVE with 0 findings.
  - Later Reviewers did produce findings. In MR-CAP-006 the Reviewer raised two Low findings that `docs/calibration-log.md` records as correct. The evidence audit, however, found the Reviewer's Infinity claim inaccurate (F3), and the owner confirmed Q4 = 2 on that basis (`eval/capstone/MR-CAP-006-human-review.json`). In CAP-HO-01 the Reviewer recorded no findings and an explicit APPROVE (`eval/capstone/CAP-HO-01-evidence-audit.json`).
  - These scored cases are not yet added to §4.4.
  - No run has produced a Reviewer REJECT.

## Criterion 4: Agents, Skills & Memory (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| At least one versioned agent definition alongside the code | Six agents, each `version: v0.2.0` | `.claude/agents/*.md` |
| At least two versioned skills alongside the code | Two | `.claude/skills/run-tests/SKILL.md` (v0.2.0); `skills/summarize-session/SKILL.md` (v0.1.0, versioned in `8575e7d`) |
| Persistent memory layout documented, with a memory-vs-context-vs-prompt rationale | Documented | `docs/module3/memory-architecture.md`, "Memory vs Context vs Prompt"; ADR-006; `.memory/project/MEMORY_INDEX.md`, including its pruning schedule |
| A reflection log with at least 3 entries, each producing a concrete agent, skill or memory update | Three entries | `docs/calibration-log.md`, "Reflection log" R1–R3. R1: Tester Bash restored. R2: Reviewer Bash removed (`28f6fbc`). R3: `TESTER_COMMAND_RULES` v1.7.2 and v1.7.4. Each cites evaluator evidence. |

**Limitations**
- **Only one of the two skills is project-specific** (`run-tests`). `summarize-session` is a generic course-image skill that was versioned for this criterion.
- **R1's failure was induced, and its pre-fix file was never committed.**
- **R3 changed the orchestrator's prompt rules, not `tester.md`.**

## Criterion 5: Orchestration & MCP Tools (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| An orchestration diagram showing the planner, implementer, reviewer, tester and at least one more role | Diagram includes the Project Manager | `docs/orchestration-diagram.md`; `docs/capstone/architecture.md` (Mermaid flowchart) |
| A routing-and-tool-grant map: which subagent calls which MCP tools, and why | Documented; grants enforced in code | `docs/routing-and-tool-grant-map.md`; `ROLE_PROFILES` in `scripts/orchestrate.py`; ADR-008 |
| An MCP persistent-storage tool and a vector retrieval tool, with schemas, classification tags and citation expectations | Storage **demonstrated** in live runs, including outcome read-back. Retrieval classification ceiling **demonstrated** (`classification_withheld` events). Vector backend **demonstrated by the host check** (`retrieval_vector_mode`). | `mcp-servers/{storage,retrieval}/{schema.json,allow-list.json}`; each run's `mcp-audit/`; ADR-007; host-verification JSON |
| Human-in-the-loop checkpoints with clear trigger criteria | Defined; plan approval **demonstrated** in every run, including a refused run before approval (MR-CAP-001) | `workflow-spec.md` §2.4; `scripts/orchestrate.py` `cmd_approve()` and `check_approval()` |

**Limitations**
- **Every agent retrieval used the keyword fallback.** All 23 audited retrievals in MR-CAP-001 to MR-CAP-006 were keyword searches; CAP-HO-01 was also keyword-only (G1). Vector search was never used inside an agent session.
- **Citation expectations are documented, not enforced** (routing map, "Citation expectations").
- **The Reviewer stage is optional in code.** It is required for acceptance only by AC-14 (G10).

## Criterion 6: Evaluation & Calibration (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| A holdout-set harness combining deterministic checks with rubric-based scoring | Deterministic evaluator (13 checks), plus a rubric scorer gated on 13/13; frozen holdouts | `eval/capstone/evaluate_orchestrated_run.py`; `eval/capstone/score_run_rubric.py`; `eval/fixtures/capstone-holdout/` (frozen in `4ff1c47`); **automated tests** in `eval/test_orchestrated_run_evaluator.py` and `eval/test_capstone_rubric_scorer.py` |
| At least 3 production-representative runs with logs or transcripts | **Demonstrated**: 7 runs, including holdout CAP-HO-01 | `eval/capstone/evidence/*/` with SHA-256 manifests; `eval/capstone/*-deterministic-report.json` |
| Each calibration entry shows what changed and ties it to an eval result or observed failure | Documented, citing reports | `docs/calibration-log.md`, for example D18 (MR-CAP-002 at 10/13 → MR-CAP-005 at 13/13) and the rubric-scorer change `428a79f`, validated on MR-CAP-006 |

**Limitations**
- **Only one holdout has been executed.** CAP-HO-02 (edge) and CAP-HO-03 (adversarial) are frozen but have not run.
- **Only two runs are rubric-scored,** each by one model judgment from the same model the agents used. No score variance has been measured.
- **The CI rubric step never scores.** It evaluates Module 3 evidence, and its pre-check fails at 74,566 tokens against a 40,000 limit (G14).
- **Some early calibration entries rest on pre-MarketRadar records,** for example the handoff-validator conversion.

## Criterion 7: Governance, Security & CI/CD (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| A role-to-tool matrix with least-privilege defaults and a documented justification to widen | Documented | `docs/governance-policy.md`, "Least-privilege default" (the widening procedure) and the per-role sections; ADR-009 |
| Policies enforced in configuration, not only in documents | **Demonstrated**: Bash hook denials in MR-CAP-003 and MR-CAP-004; **automated tests** in CI | `mcp-servers/*/allow-list.json`; `scripts/enforce_bash_scope.py`, `scripts/enforce_approval_gate.py`; `--allowedTools` per role; `eval/test_policy.py` |
| Prompt, skill, tool-contract and policy changes must pass the relevant eval or policy test before merging | Configured in CI. Policy Test Suite runs on every change; the Evaluation Harness (7 gating test files) runs on agent-affecting paths. Required checks are under branch protection. | `.github/workflows/ci.yml`; `docs/ci-step-design.md` |
| Real audit-log entries covering agent actions, tool calls, policy decisions, human approvals, failures, retries and rollbacks | **Demonstrated** | per-run `events.jsonl`, `hook-audit/`, `mcp-audit/`, and `approval.json` in each preserved run; retry, escalation and verified rollback in `eval/capstone/evidence/C7-DRILL-01-20261203T031207Z.md` (`222c718`) |
| Secrets handling and data classification demonstrated | **Demonstrated** | tests run with no credential variables or readable credential path (host checks; containment logs); `classification_withheld` events in the retrieval audit logs; red-team records in `eval/red-team-prompts.md` and `eval/red-team-results.md` |

**Limitations**
- **Branch protection exempts administrators** (`non_admins`).
- **The CI governed-file and policy classifiers match `.agents/` and `.skills/`, not `.claude/agents/` or `.claude/skills/`** (`.github/workflows/ci.yml:37–48`).
  - Changes under `.claude/` still trigger the Evaluation Harness, and the Policy Test Suite runs on every change.
  - The Governed File Check may skip such changes. This was observed from the workflow file, not from a CI run.
- **Two jobs are advisory only:** Advisory Code Review (needs `ANTHROPIC_API_KEY`) and the rubric step.
- **Two governance controls have never fired in a live run:**
  - **Agent approval-forgery prevention** is covered by automated tests only (AC-03b).
  - **Rollback after a scope escalation** is covered by fake-binary tests only (G9).

## Criterion 8: Right-Tool Decisions & ADRs (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| Every major step classified as agentic, deterministic or human-reviewed, with a rationale | Documented, including the capstone pipeline steps | `docs/step-classification.md` |
| At least one stable agentic step converted to deterministic code, with before/after evidence on latency, cost, predictability and audit clarity | **Demonstrated** for the dependency-audit report (ADR-003). Agent: 33.6–38.3 s, $0.054–$0.137, incomplete package lists. Deterministic: 21.7–24.9 ms of report generation, $0, byte-identical output. Audit clarity compared qualitatively. | `eval/capstone/evidence/criterion8-dependency-conversion/` (`4b78452`, `MANIFEST.sha256`); `docs/calibration-log.md`, "Dependency-audit conversion measurement" |
| ADRs on rubric design, memory layout, MCP boundaries, subagent scoping and routing, governance policy, and the conversion | All six areas covered | ADR-005, ADR-006, ADR-007, ADR-008, ADR-009; ADR-001 and ADR-003 (conversion) |
| Each ADR has context, decision, rejected alternatives, evidence, consequences and open risks | All nine have these sections | `docs/adr/ADR-001` … `ADR-009` |

**Limitations**
- **The agent baseline for ADR-003 was reconstructed after the conversion.** Its three sessions had truncated npm output, and the end-to-end latency comparison is not like for like.
- **Audit clarity was assessed qualitatively.**
- **ADR-001's measurements predate MarketRadar and have no transcripts,** and that validator is not on the capstone path.
- **Three ADRs are not accepted yet.** ADR-002 and ADR-004 are "Proposed". ADR-003 is "Implemented and measured; formal acceptance pending".

## Criterion 9: Production Integration & Tool-Evolution Drill (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| The complete agent, deterministic and human workflow runs end to end on real or representative data | **Demonstrated** on the real public codebase, each run with a human plan approval, deterministic gates and the outcome record read back. **Four complete five-role runs** (Planner, Implementer, Code Reviewer, Tester, Project Manager): MR-CAP-002, MR-CAP-005, MR-CAP-006 and CAP-HO-01. **One complete four-role run** without a Reviewer: MR-CAP-001, which predates `--review` and is the first-run baseline only, not an acceptance run (AC-14). | `eval/capstone/evidence/`; `run.json` `review_required` and `status` in each run |
| Reliability controls | Per-step timeout of 900 s: implemented, not exercised live. Attempt limit and retry routing after a Tester FAIL: **demonstrated** (C7-DRILL-01). Escalation: **demonstrated** (MR-CAP-003, MR-CAP-004, C7-DRILL-01). Rollback: **demonstrated** (C7-DRILL-01). | `scripts/orchestrate.py`; `workflow-spec.md` §2.6, AC-09 |
| Cost controls | $0.60 per step and $2.00 per run, bound to the approval; **automated tests**; recorded and respected in live runs (MR-CAP-006: $0.33 of $2.00) | `workflow-spec.md` E-5, AC-11; `run.json` `limits` |
| The drill documents the change attempted, what broke, what improved, what the eval detected, what was fixed, and the final result | Documented, citing evaluator reports | `docs/calibration-log.md`, "Capstone tool-evolution drill: D18"; `docs/capstone/impact-report.md` §4 |

**Limitations**
- **Three failure paths have never happened in a live run:** a budget stop, a step timeout and a Reviewer REJECT (G7).
- **C7-DRILL-01 was a controlled drill in an isolated clone,** with a deliberately failing test. Its setup is owner-reported, and its rollback store was not preserved.
- **The live runs are seven small tasks against one service.** There is no production deployment.

## Criterion 10: Iteration Narrative & Impact (proposed 3)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| Results compared against the Module 1 baseline on quality, review latency, defect rate, cycle time and cost per run, with proxies explained | Compared on all five metrics. Each row is labelled non-comparable, and the proxy is explained. | `docs/capstone/impact-report.md` §2; `workflow-spec.md` §6.1–6.3 |
| At least two improvement cycles, each a change made because of evidence plus a confirming rerun | Cycle 1 **demonstrated**: Tester command governance, MR-CAP-002 at 10/13 → MR-CAP-005, MR-CAP-006 and CAP-HO-01 at 13/13. Cycle 2: contained-test loopback fix; the "before" (41/43) is **owner-reported**, the "after" is **demonstrated** (17/17 host check; 45/45 and 48/48 contained in live runs). | `impact-report.md` §4–5 |
| A stakeholder-ready impact report | Present | `docs/capstone/impact-report.md`; `docs/capstone/stakeholder-one-pager.md` |

**Limitations**
- **The Module 1 baseline is owner-reported** (the source repository was not inspected), and two of its values are approximate.
- **No like-for-like control and no production defect rate.** The defect measure is a proxy for process violations. Across the seven runs the task, the pipeline version and the agent model (Opus to Sonnet after MR-CAP-005) all changed, so the cost drop cannot be credited to the workflow.
- **Cycle 2's failing state was never preserved.**

## Criterion 11: Stakeholder Communication (proposed 2)

| Level 3 requirement | Status | Evidence |
|---|---|---|
| A one-pager translating the results and next steps for stakeholders | Present. It explains the risks addressed and states that hours saved and dollars recovered were not measured. | `docs/capstone/stakeholder-one-pager.md` |
| A 5–10 minute walkthrough for technical and semi-technical viewers | Exported duration verified at 7:08. It shows the repository setup, governed workflow and reviewer-facing evidence. | `MarketRadarCapstone.mp4`, submitted via the separate walkthrough link field |
| All submitted artifacts sanitized | A targeted review checked the submission material for common credential patterns and reviewed sampled video frames. Sampled footage shows an owner-local file path and machine name. | Examples at about 4:40 and 5:20. The final uploaded copies and their sharing permissions have not been verified. |

## Criterion 12: Clarity & Flow (proposed 3)

- The presentation proceeds through the baseline problem, architecture, live run, governance and evaluation, tool choices, impact, and operations. Evidence: `docs/capstone/walkthrough/index.html`.
- The video opens on the repository quickstart, shows the plan and approval gate around 3:20 and the recorded MCP storage action and 13/13 evaluation around 5:20, then shows the [PR #9 audit trail](https://github.com/htrillo95/marketradar-agentic-harness-cicd/actions/runs/49437319882) around 6:00 and the impact report around 6:40.

## Criterion 13: Design (proposed 3)

- The presentation uses a consistent layout and includes an orchestration diagram, agent-versus-code decision tables, and charts showing recorded evaluation and cost results.
- Evidence: `docs/capstone/walkthrough/index.html`, the architecture write-up, and the final video.

## Review boundaries and findings

- The exported file duration and sampled screen content were verified. The narration and the frames between samples were outside this review.
- A local file path appears around 4:40 and the machine name appears around 5:20. The credential-pattern scan covered the selected submission documents. It did not cover the entire repository history, video or audio.
- Reviewer access to the submitted video link and GitHub branch was outside this local review.
