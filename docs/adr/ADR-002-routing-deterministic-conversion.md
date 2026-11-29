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

Pending measurement and integration.

## Open risks

Added 2026-11-29; the decision above is unchanged.
- **Still Proposed, with no evidence.** No measurement of an agentic router exists, and no measurement of this script in use. The router entered the repository with the course-template commit `deb4c6a`.
- **It is a sample, not the capstone routing.** Capstone runs are routed by the fixed sequence in `scripts/orchestrate.py`, not by changed file paths. Nothing in the orchestration code, `CLAUDE.md` or the hook settings calls `scripts/route_task_deterministic.py`. It is exercised only by `eval/test_deterministic_router.py` in the CI eval gate.
- **The default can hide misrouting.** Unmatched paths go to `implementer` by design (`docs/step-classification.md`, "Path-based routing"). A path that should have gone elsewhere is routed silently, not reported.
