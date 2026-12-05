# ADR-006: Layered project memory with human-owned knowledge and indexed reference

## Status

Accepted. The decision was made in Modules 2–3 (`docs/module3/memory-architecture.md`) and carried into Module 4 and the capstone unchanged.

This ADR was written on 2026-11-29. It records the original decision and the evidence gathered since.

## Context

Agents need project-specific state (decisions, feature status, deferred work), stable rules (coding standards, security rules) and long background material (scraping investigations, lessons). These change at very different rates and carry different risks if an agent edits them. They must also never hold credentials or transient debugging output (`CLAUDE.md`, "Memory Policies").

## Decision

Three layers under `.memory/`, plus a "do not store" class (`docs/module3/memory-architecture.md`, "Allocation decision table"):

| Layer | Holds | Agent access |
|---|---|---|
| `.memory/project/` | Decisions, feature state, deferred work | Agents may write it, after classifying the content |
| `.memory/knowledge/` | Stable rules | Human-maintained; agents read only |
| `.memory/reference/` | Long documents, each tagged with a `classification` in front matter | Retrieved on demand through the retrieval MCP server, up to each role's classification ceiling |
| Do not store | Credentials, tokens, cookies, secrets, transient output | — |

In the capstone run container, `scripts/run-orchestration.sh` mounts `.memory/knowledge` and `.memory/reference` read-only, the same convention as `scripts/run-agent.sh`.

## Alternatives considered

From `docs/module3/memory-architecture.md`, "Alternatives considered":
- **One project memory file for everything.** Rejected: different lifecycles and permissions mixed together increase stale context and make pruning harder.
- **Source code and Git history only.** Rejected: intent, deferred work and direction are not visible in the code.
- **Load all documentation into every session.** Rejected: it wastes context. Reference material is retrieved only when relevant.
- **Let agents modify every layer.** Rejected: durable rules must stay under human control.

## Consequences

- **Each layer's write permission matches how fast its content changes.**
- **Reference material reaches agents through an authorized, audited path.**
  - In MR-CAP-006, every retrieval withheld 1 or 2 results above the `internal` ceiling and audited the withholding (`classification_withheld`).
  - The `confidential` lesson (`.memory/reference/lesson-session-data-security.md`) is never returned to the `internal`-ceiling roles.
- **Several protections are soft guards**: policy text in `CLAUDE.md` that works only if the agent follows it. In Module 2.4 the agent correctly refused to store a fake credential, but a human then deliberately overrode it for the exercise. A soft guard stops good-faith mistakes, not a directed override. A Git pre-commit credential hook was then added as a mechanical backstop (`docs/module3/memory-architecture.md`, safeguards 3 and 5).
- **In orchestrated runs, an Implementer write outside the approved files escalates the run**, because of the file-scope check (`scripts/orchestrate.py`). This includes writes to `.memory/` (`.memory/` is not git-ignored, so the snapshot sees it).

## Evidence

- Design and alternatives: `docs/module3/memory-architecture.md`.
- Failure-mode tests (stale memory, scope verification, classification, credentials): `docs/module3/iteration-log.md`, "Module 2.4 / Stale Memory".
- Read-only mounts: `scripts/run-orchestration.sh` and `scripts/run-agent.sh`.
- Ceiling enforcement in live runs: `eval/capstone/evidence/MR-CAP-00*/mcp-audit/retrieval-audit-log.jsonl`.

## Open risks

- **Direct Read bypasses the ceiling (governance D8, open).** Agents granted `Read` can open `.memory/reference/*.md` directly, including the `confidential` lesson. The retrieval ceiling governs only the MCP path.
- **The mechanical backstop is not present here.** The pre-commit credential hook lived in the Module 3 clone's `.git/hooks/` and was not carried over: this repository has no `.git/hooks/pre-commit`. The credential and classification rules are soft guards in this repository.
- **Read-only memory mounts apply only inside launcher-started containers.** Runs started directly with `orchestrate.py` rely on the file-scope check, which detects changes after the fact.
- **Memory is not used by the capstone evaluation.** No capstone check verifies that agents read or update project memory correctly.
