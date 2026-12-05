# Routing and Tool-Grant Map

The current map for orchestrated runs, taken from the implementation:
- **Tool grants:** `ROLE_PROFILES` and `child_command()` in `scripts/orchestrate.py`.
- **MCP grants:** `mcp-servers/storage/allow-list.json` and `mcp-servers/retrieval/allow-list.json`.
- **Policy and justifications:** `docs/governance-policy.md`, which wins on any conflict.
- **Diagram:** `docs/orchestration-diagram.md`.
- **History:** the Module 3 map, with its historical role table and the Module 4.1 policy clarification, is kept at `docs/module3/routing-and-tool-grant-map.md`. The earlier version of this file was the course template; its history stays in Git.

## Roles and grants

Every agent role runs as its own headless `claude -p --agent <definition>` process with:
- `--permission-mode dontAsk`: any tool not on its list is denied;
- `--strict-mcp-config`: only the storage and retrieval servers load;
- `AGENT_ROLE=<role>`, which the MCP servers authorize on;
- a cost budget, `--max-budget-usd` (see below).

| Role (agent definition) | Receives | Produces | Allowed tools | Explicitly denied | Storage MCP | Retrieval MCP | Why this scope |
|---|---|---|---|---|---|---|---|
| Planner (`planner`) | Task goal, acceptance criteria, context | `### Plan`, `### Files`, `### Risks`, `### Acceptance Check` | Read, Grep, Glob, `retrieve` | Edit, Write, NotebookEdit, Bash | none | `internal` ceiling | Plans from the repository without changing it or running commands; its file list becomes the approved scope |
| Implementer (`implementer`) | Approved plan, approved file list, prior findings | Changes to approved files; `### Changes Made`, `### Files Modified`, `### Notes` | Read, Grep, Glob, Edit, Write, `retrieve`, `write_entry` | Bash, NotebookEdit | `write_entry` | `internal` ceiling | The only role that edits files. No Bash, so it cannot run tests or commands; scope is checked after its session |
| Code Reviewer (`marketradar-code-reviewer`, `AGENT_ROLE=reviewer`) | Approved plan, measured changed files, Implementer report | Findings with severities; `### Verdict` APPROVE or REJECT | Read, Grep, Glob, `retrieve` | Bash, Edit, Write, NotebookEdit, WebFetch, WebSearch | none | `internal` ceiling | Read-only review; the same grants as the CI advisory review (`scripts/run-reviewer.py`) |
| Tester (`tester`) | Acceptance criteria, measured changed files, Implementer report, `TESTER_COMMAND_RULES` | `### Result` PASS or FAIL, with evidence | Read, Grep, Glob, `retrieve`, `Bash(npm --prefix tracker-api test)`, `Skill(run-tests)` | Edit, Write, NotebookEdit | none | `internal` ceiling | Verifies independently of the Implementer. Bash is limited to the one test command, enforced again before execution by `scripts/enforce_bash_scope.py`. The tests themselves run through `scripts/contained_test_shell.py` as uid 65534. |
| Project Manager (`project-manager`) | Task id, implementation summary, review outcome, test results | One outcome record, `task-outcome/<task_id>` | `write_entry` | Read, Grep, Glob, Edit, Write, NotebookEdit, Bash | `write_entry` | denied | Records the outcome only; it needs no file access and no retrieval |
| Orchestrator (`scripts/orchestrate.py`, not an agent session) | Task file; each role's output | Routing, approval checks, escalation, `run.json` and `events.jsonl` | n/a (Python process) | n/a | `read_entry`, `list_entries`, `audit_read` granted; reads back the outcome record | denied | Coordinates and verifies; performs no specialized work |

**No role has** `update_entry` or `delete_entry` (empty allow-list entries). `dependency-auditor` is a governed role outside this pipeline (`docs/governance-policy.md`).

**Deny rules for every role** (`protected_paths()` in `scripts/orchestrate.py`). Read, Edit and Write are denied on:
- `~/.claude` and `~/.claude.json` (Claude authentication);
- `/proc` (process environments, which hold any API key or token);
- the runs directory (evidence, approvals and the MCP store, which must be reached only through the MCP servers);
- the repository's `.git` (hooks and config).

In the run container, `.git` is also mounted read-only.

**Cost limits** (recorded in `run.json` and bound to the approval). Each session gets `--max-budget-usd` of the per-step budget (default $0.60), capped by the run budget left (default $2.00, planning included). A budget stop escalates the run.

## Routing

1. **Planner.** The orchestrator parses the `### Files` list and hashes `plan.md`. The run stops at `awaiting_approval`.
2. **Human approval** (`orchestrate.py approve`). `run` refuses if the plan, the file list, the review flag or the cost limits changed after approval.
3. **Implementer.** Any changed file outside the approved list escalates.
4. **Code Reviewer**, when the plan was created with `--review`. This is required for capstone acceptance runs (workflow spec AC-14).
   - REJECT means any `Severity: High` finding, an explicit REJECT, or no readable verdict.
   - A REJECT returns to the Implementer and counts against `--max-attempts` (default 2).
5. **Tester.** The orchestrator escalates on:
   - any Bash command other than the exact test command, even a denied one;
   - a PASS without a successful exact-command call;
   - a test run without a containment record, or a refused one;
   - in the dedicated container, a test run that is not network-blocked.

   A FAIL returns to the Implementer within `--max-attempts`.
6. **Project Manager** records the outcome. The orchestrator reads it back through storage.

All escalation and failure conditions are listed in `docs/capstone/workflow-spec.md` §2.6.

## MCP tool contracts

From `mcp-servers/*/server.py`. Tool input schemas are generated from these function signatures by FastMCP. The `schema.json` files list only the operations, plus the classification levels and the data store.

| Tool | Inputs | Returns | Notes |
|---|---|---|---|
| `retrieve` | `query: str`, `top_k: int = 5` | A list of documents, each with `id`, `title`, `classification`, `text`, `similarity_score` (null for keyword results), `retrieval_method` (`vector` or `keyword`) | Corpus: `mcp-servers/retrieval/corpus.json` plus chunked `.memory/reference/*.md`. Vector search (all-MiniLM-L6-v2, sqlite-vec) with a 0.65 similarity threshold, falling back to FTS5/BM25 keyword search. Results above the role's ceiling are withheld (`classification_withheld`). Untagged documents count as `confidential`. |
| `write_entry` | `key: str`, `value: str` | `{"ok": true, "key": ...}` | SQLite store (`STORAGE_STORE`) |
| `read_entry` | `key: str` | `{"key": ..., "value": ...}` (`value` is null when absent) | |
| `list_entries` | none | `{"keys": [...]}` | |
| `update_entry` | `key: str`, `value: str` | `{"ok": true, "key": ...}` | No role is granted it |
| `delete_entry` | `key: str` | `{"ok": true, "deleted": ...}` | Soft delete; no role is granted it |
| `audit_read` | `limit: int = 50` | `{"entries": [...]}` | Orchestrator only |

Classification levels, from least to most sensitive: `public`, `internal`, `confidential`. Every retrieval-granted role has the `internal` ceiling.

## Citation expectations (documented, not enforced)

**Expectation:** when an agent's report relies on a retrieved document, it names the document by its `id` (for example `lesson-source-adapter-isolation#0`) and the `retrieval_method` the result came from.

**Status: not enforced.**
- The agent definitions and the orchestrator's prompts do not require it.
- The evaluator does not check it.
- No run has shown it. In MR-CAP-006 the Code Reviewer described the retrieved lessons by topic ("scraping feasibility, authentication and empty-scrape diagnostics"), not by `id`.
- This is not an acceptance criterion. Enforcing it would need a change to the agent definitions or the handoff prompts.

What is recorded regardless: every retrieval is audited in `mcp-audit/retrieval-audit-log.jsonl` with the role, the number of results returned and withheld, the ceiling and the method ("via vector" or "via keyword"). **The audit log does not record document ids or queries.** The queries are visible in the agents' transcripts (the `retrieve` tool calls), but which documents a role received can be traced only from the tool results in those transcripts, not from the audit log.
