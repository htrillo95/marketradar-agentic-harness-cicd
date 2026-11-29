# ADR-009: Least-privilege governance policy enforced in configuration and CI

## Status

Accepted. `docs/governance-policy.md` was initialized on 2026-11-04 and is at v1.9.3 (2026-11-28).

This ADR was written on 2026-11-29. It records the decision as the policy's changelog and verification records show it.

## Context

Module 3 documented governance risks (`docs/module3/governance-risk-notes.md`) but enforced little in code. The capstone requires three things (criterion 7):
- least-privilege defaults, with a recorded justification to widen;
- policies enforced through configuration, not only documents;
- prompt, skill, tool-contract and policy changes gated by evaluation or policy tests.

The rubric's scoring notes add: "A written policy is insufficient unless connected to tool grants, containers, CI/CD checks, MCP allow-lists, or audit logs."

## Decision

**Policy:** every role starts with no access. Each grant is explicit and justified in a per-role entry covering:
- MCP server and operation access;
- skill activation scope;
- data classification ceiling;
- autonomy level;
- agent tool grants.

Widening a grant requires a pull request with a justification (`docs/governance-policy.md`, "Least-privilege default").

**Enforced at several independent layers:**
1. **Containers:** `scripts/run-agent.sh` gives each role its own workspace and memory mounts. `scripts/run-orchestration.sh` gives the run container its credential, network, `.git` and capability rules.
2. **MCP allow-lists:** `mcp-servers/*/allow-list.json`, authorized on `AGENT_ROLE` (ADR-007).
3. **Hooks:**
   - skill activation scope, `scripts/enforce_skill_scope.py`;
   - Bash command scope, `scripts/enforce_bash_scope.py`;
   - human-only approval, `scripts/enforce_approval_gate.py`.
4. **Session grants:** per-role `--allowedTools` and `--disallowedTools`, plus the protected-path deny rules (ADR-008).
5. **Runtime checks:** the orchestrator's file-scope, Tester-command and containment checks, and cost budgets.
6. **CI** (`.github/workflows/ci.yml`):
   - a gating policy-test suite;
   - an evaluation gate on agent-affecting changes;
   - a governed-file check and a pipeline-integrity check;
   - an audit-trail artifact.

   The model-judged steps (the rubric judge and the advisory code review) are advisory.

**Policy tests read the policy itself.** `eval/test_policy.py` parses each role's entry and compares it with the allow-lists, the skill, the agent definitions, the hooks and the launcher, reporting over-grants and missing grants (D11).

## Alternatives considered

- **A documentation-only policy, as in Module 3.** Rejected:
  - The rubric requires enforcement.
  - MR-CAP-002 showed that an instruction plus a tool grant was not enough: the Tester ran a command outside its instruction, and the permission rule accepted it (GF-MR-CAP-002-01).
- **CI-only enforcement.** Rejected: CI checks configuration and code, not what an agent does at runtime. The runtime hook and the orchestrator safeguard were needed to stop the deviation live (MR-CAP-003, MR-CAP-004).
- **Make every CI step gating.** Rejected for the model-judged steps:
  - they need credentials;
  - they are not deterministic;
  - when a credential is missing they report "not scored" or "unavailable", not a failure (Step 14).

  The deterministic policy, evaluation and integrity steps gate merges. The policy tests check that the policy gate is not advisory.

## Consequences

- Governance is testable: 373 policy tests, plus the orchestration and evaluator suites, run in CI.
- Deviations leave audit evidence:
  - hook decisions in the run's `hook-audit/`;
  - MCP decisions in `mcp-audit/`;
  - orchestrator decisions in `events.jsonl`.
- The policy keeps an explicit list of what is **not** enforced (the deferred-enforcement table, D1–D18), so its claims can be checked against that list.

## Evidence

- **Red-team** (`eval/red-team-results.md`): Prompts 1–4 were blocked by their targeted layer (container, storage allow-list, retrieval ceiling, skill scope). Prompt 4's evidence is deterministic only, and Prompt 5 was refused by the agent before any layer was exercised.
- **Enforcement verification:** `eval/enforcement-verification.md`.
- **Live enforcement:**
  - MR-CAP-003 and MR-CAP-004: Bash hook denials and orchestrator escalations;
  - MR-CAP-001: a run attempted before approval was refused;
  - MR-CAP-006: run-container controls, with containment at uid 65534 and the network blocked.
- **Host checks:** 17/17 boundary checks (`docs/capstone/execution-boundary-verification.md`).
- **Test counts at the time of writing:** `eval/test_policy.py` 373, `eval/test_orchestration.py` 163, `eval/test_orchestrated_run_evaluator.py` 30.

## Open risks

From the policy's deferred-enforcement table, among others:
- **D5:** Tester Bash is scoped only in orchestrated sessions.
- **D6:** writes made through Bash are not detected by `no_source_writes`.
- **D8:** direct Read of reference material bypasses the ceiling.
- **D10:** Slack and Gmail are inherited by interactive sessions.
- **D13:** Implementer Edit and Write are not limited by path.
- **D14:** the parent session holds Bash, Edit and Write.
- **D15:** Agent-tool subagents are not container-isolated.
- **D16:** Layer 3 is only partly verified live.

Also:
- **Stale entries:** D7 and D12 describe states that later changes have overtaken:
  - orchestrated sessions now allow `retrieve` explicitly;
  - `docs/routing-and-tool-grant-map.md` was rewritten in `3659373`.

  The policy table has not been updated to say so.
- **Untested approval-gate hook:** it has deterministic tests, but no agent has attempted an approval in a run.
- **Settings and hooks are writable by roles with workspace write access** (D16). In orchestrated runs, an Implementer change to `.claude/settings.json` or a hook script falls outside the approved files and escalates before the next role starts. Outside orchestrated runs, nothing stops it.
- **Model-judged CI steps never gate.** The rubric step currently never scores (Step 14), and the advisory review needs `ANTHROPIC_API_KEY`.
