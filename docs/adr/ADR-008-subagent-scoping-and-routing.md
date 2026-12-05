# ADR-008: Deterministic orchestrator with separately scoped role sessions

## Status

Accepted. Implemented in `scripts/orchestrate.py` (Capstone Milestone 2). It was extended with the opt-in review stage (governance v1.6.0), the D18 Tester controls (v1.7.0–v1.7.4), and the budget and containment controls (v1.9.0).

This ADR was written on 2026-11-29.

## Context

`CLAUDE.md` defines the sequence Planner → human approval → Implementer → Tester → completion or escalation. Module 3 ran it with an in-session orchestrator and Agent-tool subagents. That arrangement has three problems:
- **No real isolation.** Those subagents inherit the orchestrator's read-write workspace, environment and MCP configuration (governance D15).
- **Routing relied on the model.** It was performed by the orchestrator model following instructions.
- **No measurable acceptance.** Nothing gave a deterministic record of what happened.

The capstone requires an orchestrator delegating to scoped planner, implementer, reviewer and tester roles plus one more, with a routing and tool-grant map (criterion 5).

## Decision

- **Routing is deterministic code.** `scripts/orchestrate.py` runs the sequence, parses outputs, enforces the approval gate, decides retries and escalation, and records `run.json` and `events.jsonl`. No model makes routing decisions.
- **Each role is its own headless session** (`claude -p --agent <definition>`) with:
  - `--permission-mode dontAsk` and a per-role `--allowedTools` and `--disallowedTools` (`ROLE_PROFILES`);
  - only the two project MCP servers;
  - its own `AGENT_ROLE` and cost budget;
  - deny rules on credentials, `/proc`, the runs directory and `.git`.
- **Five roles:** Planner, Implementer, Code Reviewer, Tester and Project Manager (grants in `docs/routing-and-tool-grant-map.md`).
  - The Code Reviewer stage is opt-in in code (`plan --review`) and required for capstone acceptance runs, as an acceptance rule (AC-14).
  - A REJECT or a FAIL returns to the Implementer, sharing one `--max-attempts` limit (default 2).
- **Tester command discipline (D18):**
  - Bash is limited to the exact `npm --prefix tracker-api test`, enforced before execution by `scripts/enforce_bash_scope.py`.
  - The orchestrator rechecks after each attempt; any other command escalates.
  - The tests themselves run contained, as uid 65534 (`scripts/contained_test_shell.py`).

## Alternatives considered

- **One agent with deterministic gates** (workflow spec §1.4). Rejected:
  - The single session would need the union of all grants: Edit, Write and Bash together.
  - MR-CAP-002 showed that even a narrowly granted agent deviates (GF-MR-CAP-002-01). Separate roles let MR-CAP-003 and MR-CAP-004 deny and escalate the Tester's deviation without touching the Implementer.

  This alternative was not prototyped or measured.
- **In-session orchestrator with Agent-tool subagents (Module 3).** Rejected for capstone runs: the subagents inherit the orchestrator's container, environment and workspace (D15), and routing depends on the model.
- **One container per role through `scripts/run-agent.sh`.** Rejected:
  - The orchestrator would need the Docker socket, which is deliberately denied (D15).
  - `run-agent.sh` passes no credential, so a Claude session inside it cannot authenticate (unverified).

  The boundary was instead placed per run (`scripts/run-orchestration.sh`), keeping per-role limits in tool grants and hooks.
- **Make the review stage mandatory in code.** Not done: the flag is already recorded in `run.json` and bound to the approval, and the evaluator's `review_gate` check handles both modes. An acceptance rule achieves the requirement with no behaviour change. The default four-role run remains for compatibility, as in MR-CAP-001.

## Consequences

- Routing is reproducible and auditable. The evaluator re-derives route, approval, scope, authorization and completion from the evidence (13 checks).
- Every role's grant is enforceable and testable. `eval/test_orchestration.py` has 163 tests, using a fake Claude binary, covering routing, approval, retries, escalation, budgets and containment.
- The Tester's deviation became a tool-evolution drill with measured results: 10 → 9 → 8 → 13 across MR-CAP-002 to MR-CAP-005 (`docs/calibration-log.md`, "Capstone tool-evolution drill").

## Evidence

- Live runs MR-CAP-001 to MR-CAP-006 with evaluator reports (`eval/capstone/`). Two complete five-role runs scored 13/13: MR-CAP-005 and MR-CAP-006 (the latter in the dedicated run container).
- Diagram and map: `docs/orchestration-diagram.md`, `docs/routing-and-tool-grant-map.md`.
- Step classification: `docs/step-classification.md`, "Capstone orchestration pipeline steps".

## Open risks

- **The Implementer's Edit and Write are not limited by path (D13).** Scope is enforced by detection after the session, not prevented. An out-of-scope edit escalates the run, and an escalated run's changes are now rolled back automatically (`09ccd1b`; workflow spec G9). A verified rollback was shown live after a test-failure escalation (C7-DRILL-01, `222c718`); rollback after a scope escalation is covered only by fake-binary tests.
- **The review stage stays optional in code**; only the acceptance rule requires it.
- **Live failure paths:** a Tester FAIL routed back, escalation at the attempt limit, and a verified rollback were shown live in a controlled drill (C7-DRILL-01, `222c718`). A review REJECT has not been seen live and is covered only by fake-binary tests (G7).
- **Concurrent runs** against the same checkout are not supported (`README.md`, "Parallel sessions").
- **Compliance sample:** two compliant Tester sessions out of five is not a compliance rate. Enforcement does not depend on compliance.
