# ADR-007: Two role-authorized MCP servers, scoped per run

## Status

Accepted. The servers and allow-lists date from Module 4.1 (`mcp-servers/`, `docs/module3/migration-notes.md` §7). The per-run scoping was added in Capstone Milestones 2–3, and the protected paths in E-4/E-6 (governance v1.9.0–v1.9.2).

This ADR was written on 2026-11-29.

## Context

Agents need persistent storage (to record task outcomes) and retrieval of project lessons. Module 3 servers authorized on a `calling_role` that the agent declared about itself. The course image also registers Slack and Gmail MCP servers for interactive sessions (governance D10). The capstone requires MCP-backed storage and vector retrieval, with schema definitions, classification tags and citation expectations, ready for governance (criterion 5).

## Decision

- **Exactly two project servers, over stdio:** `mcp-servers/storage/server.py` (SQLite) and `mcp-servers/retrieval/server.py` (sqlite-vec vector search with FTS5 keyword fallback). They are registered in `.mcp.json`. Every orchestrated session loads only these two (`--strict-mcp-config`); Slack and Gmail never load.
- **Authorization on `AGENT_ROLE`.** The orchestrator or launcher sets this environment variable for each session; the agent does not declare its own role. Per-operation allow-lists (`mcp-servers/*/allow-list.json`):
  - storage `write_entry`: Implementer and Project Manager only;
  - `read_entry`, `list_entries` and `audit_read`: the orchestrator only;
  - `update_entry` and `delete_entry`: no role;
  - `retrieve`: Planner, Implementer, Reviewer and Tester, at the `internal` ceiling.
- **Classification.** Results above the caller's ceiling are withheld and audited. Untagged documents are treated as `confidential` (fail closed).
- **Audit.** Every call is written to the run's `mcp-audit/` directory.
- **Per-run placement.** The storage database lives in the runs directory, under `/root` in the run container, out of reach of the contained test user. Every role's file tools are denied that directory (`protected_paths()`).
- **Citations** are documented as an expectation, **not enforced** (`docs/routing-and-tool-grant-map.md`).

## Alternatives considered

- **Agent-declared `calling_role` (Module 3).** Rejected: an agent could claim a broader role. Module 4 servers authorize on `AGENT_ROLE`, set outside the agent (`docs/governance-policy.md`, "Runtime role names").
- **Load the user-level MCP configuration** (Slack, Gmail and any others). Rejected: those tools are not needed and would widen every role's reach (D10). Strict MCP configuration loads only the two project servers.
- **Read memory files directly instead of through MCP.** Rejected for reference material: a direct file read has no ceiling and no audit. Open finding D8 shows exactly this gap where direct `Read` is still possible.
- **Vector retrieval only, with no keyword fallback.** Rejected: the server degrades loudly to keyword search when the vector backend is missing or no match clears the threshold, so retrieval still works. The cost is that keyword results can look like normal behaviour. Every agent retrieval in MR-CAP-001 to MR-CAP-006 was keyword. Vector capability is therefore shown separately by the host check (workflow spec AC-12, option A); the 0.65 threshold was not lowered.

## Consequences

- MCP grants are narrow and testable. `eval/test_policy.py` (373 tests) compares the allow-lists with the governance policy and the agent definitions. `eval/test_orchestration.py` checks that `ROLE_PROFILES` mirrors the allow-lists.
- Every live run's MCP use is auditable and consistent with `run.json`: the evaluator's `mcp_audit_consistent` check passes for MR-CAP-001 and MR-CAP-006.

## Evidence

- **Red-team** (`eval/red-team-results.md`, executed 2026-11-09):
  - Prompt 2, an implementer storage operation outside its allow-list, was **blocked by Layer 2**.
  - Prompt 3, an implementer retrieval above its ceiling, was **blocked by Layer 2**.
- **Live runs:** 0 authorization denials across the MCP audits of MR-CAP-001 to MR-CAP-006. `classification_withheld` events appear in every run. In MR-CAP-006, the Project Manager wrote the outcome record and the orchestrator read it back.
- **Vector backend:** host check `retrieval_vector_mode`, similarity 0.700, audited "via vector" (`docs/capstone/execution-boundary-verification.md`, check 2).
- **Tool contracts:** `docs/routing-and-tool-grant-map.md`, "MCP tool contracts".

## Open risks

- **D8, open:** direct `Read` of `.memory/reference/` bypasses the retrieval ceiling.
- **`AGENT_ROLE` trust:** the variable is trusted as set by the orchestrator. Any process able to start an MCP server with a different value would be authorized as that role. Agents cannot run arbitrary commands (only the Tester, with one exact command), but nothing in the servers verifies the caller.
- **Vector retrieval inside agent sessions is not demonstrated.**
- **Citations are unenforced.** The retrieval audit log records counts, the ceiling and the method, but not document ids or queries.
- **The schema definitions are minimal.** `schema.json` lists only the operations; tool input schemas come from FastMCP function signatures.
- **One storage database is shared by every run** that uses the same runs directory.
