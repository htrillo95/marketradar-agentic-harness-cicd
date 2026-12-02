# ADR-002: Convert path-based routing step from agent to deterministic code

## Status

Proposed

## Context

The workflow contains a routing step that assigns work to a role based on changed file paths. The decision is structural: files under `tests/` go to the tester, files under `docs/` go to documentation/project-management work, and source changes go to the implementer. The main edge case is an unmatched path.

## Decision

Replace the agentic routing step with `scripts/route_task_deterministic.py`, which applies explicit ordered path rules and defaults unmatched paths to `implementer`.

## Alternatives considered

- Keep the agentic router. Rejected for the sample because the behavior is a lookup table, not judgment.
- Convert to deterministic code. Preferred, pending integration and full measurement.
- Keep both router and agent as fallback. Rejected because that preserves cost and governance complexity for a structural operation.

## Consequences

Added 2026-11-29 from the facts already recorded; the decision is unchanged.
- **Routing for the sample is a fixed lookup.** Ordered path rules, with unmatched paths defaulting to `implementer`, give the same role for the same input (`docs/step-classification.md`, "Path-based routing"). This is covered by `eval/test_deterministic_router.py`.
- **No consequence has been measured** for latency, cost or routing quality, because the conversion has not been integrated (see Evidence).

## Related decisions

Builds on ADR-001. Two lessons from that conversion shaped this one: identify the input class an agent handled by judgment that a script might miss, and write a test for it; mark model-only rubric dimensions as not applicable rather than failures.

## Evidence

Verified on 2026-12-02 from the repository. This is implementation and test evidence only; there is no measured before-and-after evidence (see the last bullet).

**Implementation: `scripts/route_task_deterministic.py`** (41 lines; added in course-template commit `deb4c6a`).
- `route_for_path()` applies ordered prefix rules, and the first match wins:
  1. `tests/` or `eval/` → `tester`;
  2. `docs/`, or any path ending in `.md` → `project-manager`;
  3. `.github/`, or `scripts/check-pipeline-integrity.py` → `orchestrator`;
  4. anything else → `implementer`.
- `route_files()` groups a list of paths by role.
- The CLI (`--changed-files`, `--output`) writes `{"routes": …}` as JSON.
- It uses the standard library only, with no model call.

**Tests: `eval/test_deterministic_router.py`** (5 tests; 5 passed in a local run on 2026-12-02). They check:
- a `tests/` path routes to `tester`;
- a `docs/*.md` path routes to `project-manager`;
- a `.github/workflows/` path routes to `orchestrator`;
- an unmatched `src/` path defaults to `implementer`;
- `route_files()` groups three paths by role.

**Not covered by the tests:** the `eval/` prefix, `.md` files outside `docs/`, `scripts/check-pipeline-integrity.py`, the rule order where two rules match the same path, and the CLI.

**CI:**
- The tests run in the gating "Run deterministic evaluations" step of the `eval-gate` job (`.github/workflows/ci.yml`, step command at line 155). That step runs when the change classifier marks a change as agent-affecting, which includes `scripts/` and `eval/`.
- `eval/test_policy.py` lists the file in `DETERMINISTIC_EVAL_FILES` (line 1062). `test_eval_gate_deterministic_step_is_gating_and_runs_in_docker` asserts that the step runs every listed file and is not `continue-on-error`.

**Not integrated:** nothing in the orchestration code, `CLAUDE.md` or the hook settings calls the script (see Open risks).

**No measurements:** no verified before-and-after measurement of latency, model cost or routing quality exists for this conversion. No agentic router run and no measured use of the script are recorded.

## Open risks

Added 2026-11-29; the decision above is unchanged.
- **Still Proposed, with no measured evidence.** Implementation and test evidence exists (see Evidence: the script, 5 passing tests, gated in CI), but no before-and-after measurement does. No measurement of an agentic router exists, and no measurement of this script in use. The router entered the repository with the course-template commit `deb4c6a`.
- **It is a sample, not the capstone routing.** Capstone runs are routed by the fixed sequence in `scripts/orchestrate.py`, not by changed file paths. Nothing in the orchestration code, `CLAUDE.md` or the hook settings calls `scripts/route_task_deterministic.py`. It is exercised only by `eval/test_deterministic_router.py` in the CI eval gate.
- **The default can hide misrouting.** Unmatched paths go to `implementer` by design (`docs/step-classification.md`, "Path-based routing"). A path that should have gone elsewhere is routed silently, not reported.
