# MarketRadar Capstone: Architecture

**Evidence labels:**
- **[Live]:** demonstrated in a preserved run.
- **[Tested]:** covered only by automated tests with a fake Claude binary.
- **[Unverified]:** documented or configured, with no live run or test.

## 1. Purpose and workflow

MarketRadar is a self-hosted Facebook Marketplace tracker: an Express 5 / TypeScript / Prisma API in `tracker-api/` and a React client in `tracker-client/`. The capstone adds a **governed pipeline for small engineering changes to `tracker-api`**, such as a regression test or a targeted bug fix.

The design goal is to make AI-made changes trustworthy without a person re-checking every step:
- A person approves the exact plan before any file changes.
- Each agent role gets only the tools its job needs.
- Test results must come from one exact, audited command.
- Every step leaves evidence that a deterministic evaluator can check afterwards.

A run starts from a task file (`task_id`, `goal`, `acceptance_criteria`) that a human writes. Nothing triggers the pipeline automatically, and the pipeline never commits, pushes or merges (workflow spec §1.1–1.2).

**Why several agents instead of one:** separate roles allow separate enforcement. A single agent would need every grant at once, including edit rights and shell access. MR-CAP-002 showed that even a narrowly granted agent can deviate. With separate roles, the Tester's deviation could be denied and escalated without changing the Implementer (ADR-008; workflow spec §1.3–1.4).

## 2. Orchestration overview

`scripts/orchestrate.py` is a deterministic Python orchestrator. It is **not a model**. Routing, approval checks, retries, escalation and record-keeping are all code. Each agent role runs as its own headless session (`claude -p --agent <role>`).

The diagram is reused from `docs/orchestration-diagram.md`:

```mermaid
flowchart TD
    classDef agent fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef det fill:#f1f5f9,stroke:#475569,color:#0f172a
    classDef human fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef stop fill:#fee2e2,stroke:#b91c1c,color:#0f172a

    T[/"Task file<br/>task_id, goal, acceptance criteria"/]:::human

    subgraph RC["Dedicated run container: scripts/run-orchestration.sh, one per command<br/>workspace rw, .git ro, uid 65534 firewall, CAP_NET_ADMIN dropped"]
        P["Planner"]:::agent
        PP["Parse ### Files<br/>hash plan.md (SHA-256)<br/>record budget limits"]:::det
        AW(["awaiting_approval"]):::det
        AC["Approval re-check<br/>plan hash, file list,<br/>review flag, limits unchanged"]:::det
        I["Implementer"]:::agent
        FS1["File-scope snapshot<br/>only approved files changed?"]:::det
        R["Code Reviewer<br/>(--review; required for acceptance runs)"]:::agent
        RV["Parse verdict<br/>High finding, REJECT or no verdict = REJECT"]:::det
        TE["Tester<br/>exact: npm --prefix tracker-api test"]:::agent
        CS["Contained test shell<br/>uid 65534, minimal env,<br/>network blocked"]:::det
        TC["Tester checks<br/>result parse, exact-command check,<br/>containment record, snapshot"]:::det
        PM["Project Manager"]:::agent
        RB["Outcome read-back<br/>storage read_entry as orchestrator"]:::det
    end

    H{{"Human approves the plan<br/>orchestrate.py approve<br/>(agents blocked by hook)"}}:::human
    DONE(["complete"]):::det
    ESC(["escalated: human review"]):::stop
    FAIL(["failed: session did not complete"]):::stop

    T --> P --> PP --> AW --> H --> AC --> I --> FS1
    FS1 -- "review planned" --> R --> RV
    FS1 -- "no review" --> TE
    RV -- "APPROVE" --> TE
    RV -- "REJECT, attempts left" --> I
    TE --> CS --> TC
    TC -- "PASS" --> PM --> RB --> DONE
    TC -- "FAIL, attempts left" --> I

    PP -. "planner changed files / no file list" .-> ESC
    FS1 -. "file outside approved list" .-> ESC
    RV -. "REJECT at --max-attempts" .-> ESC
    TC -. "unauthorized command, PASS without exact command,<br/>missing or refused containment, network not blocked,<br/>FAIL at --max-attempts" .-> ESC
    RC -. "cost budget hit (per step or per run)" .-> ESC
    RC -. "non-zero exit, error, 900 s step timeout" .-> FAIL
```

*Blue: agent session. Grey: deterministic code. Amber: human. Red: terminal status that stops for a human.*

### The five agent roles

| Role | Job | Tools | MCP |
|---|---|---|---|
| Planner | Plan the change and list the files | Read, Grep, Glob | retrieve |
| Implementer | Edit the approved files only | Read, Grep, Glob, Edit, Write (no Bash) | retrieve, write_entry |
| Code Reviewer | Review the change; APPROVE or REJECT | Read, Grep, Glob | retrieve |
| Tester | Run exactly `npm --prefix tracker-api test`; PASS or FAIL with evidence | Read, Grep, Glob, `Bash(npm --prefix tracker-api test)`, `Skill(run-tests)` (no Edit or Write) | retrieve |
| Project Manager | Record the outcome as `task-outcome/<task_id>` | write_entry only | write_entry |

**How the roles are constrained:**
- **Every session runs with:**
  - `--permission-mode dontAsk`, so any tool not on its list is denied;
  - `--strict-mcp-config`, so only the two project MCP servers load;
  - its own `AGENT_ROLE`;
  - a cost budget.
- **Denied to every role:** reading or writing Claude credentials, `/proc`, the runs directory and `.git`.

Full grants and justifications: `docs/routing-and-tool-grant-map.md`, `docs/governance-policy.md`.

**Retries and limits:**
- A review REJECT or a Tester FAIL returns to the Implementer. Both share one attempt limit, `--max-attempts` (default 2).
- **Bound to the approval:** the cost limits ($0.60 per agent session and $2.00 per run by default) and the step timeout (900 s). They are set at planning, and `run` refuses if they changed after approval.
- **Not bound to the approval:** `--max-attempts`, which is chosen when `run` starts and recorded as `limits.max_attempts`.

## 3. Deterministic steps and human checkpoints

**Deterministic steps** (no model; workflow spec §2.3, `docs/step-classification.md`):
- **Planning and approval:** parsing the plan's file list; hashing `plan.md` and binding the approval to it.
- **After each session:** a file-scope snapshot.
- **Review and test parsing:** the review verdict and test result are read so that they fail closed; the Tester's command is checked.
- **Test environment:** the contained test shell.
- **Recording and evaluation:** reading back the outcome record, automatic rollback, and the 13-check post-run evaluator (`eval/capstone/evaluate_orchestrated_run.py`), which is run manually after a run.

**Human checkpoints:**

| Checkpoint | How it's enforced |
|---|---|
| **Plan approval** | Every run stops at `awaiting_approval`. `orchestrate.py approve` records the approver and binds the approval to the plan hash, file list, review flag, cost limits and step timeout. `run` refuses if any of these changed. A PreToolUse hook (`scripts/enforce_approval_gate.py`) denies any agent attempt to record an approval. |
| **Escalation review** | Any `escalated` or `failed` run stops for a person. No further role starts. |
| **Merge** | Outside the pipeline. A person commits through a pull request, where CI's required checks apply. |

## 4. Container architecture and execution boundaries

Every `plan`, `approve`, `run`, `status` and `verify` command starts its own short-lived container through `scripts/run-orchestration.sh` on the Docker host.

| Boundary | Implementation |
|---|---|
| Filesystem | Repository mounted read-write. `.git`, `.memory/knowledge` and `.memory/reference` mounted read-only. Runs directory outside the repository (`MARKETRADAR_RUNS_DIR`, default `~/.marketradar/orchestration-runs`). Worktrees refused. No Docker socket. |
| Network | The entrypoint (`scripts/orchestration-entrypoint.sh`) installs iptables and ip6tables rules for the test user, uid 65534. **Permitted:** loopback (`127.0.0.0/8` and `::1`), so tests can reach servers they start themselves. **Blocked:** DNS, including Docker's embedded resolver at `127.0.0.11`, and all external IPv4 and IPv6 traffic. The entrypoint checks this as the test user, drops `CAP_NET_ADMIN` and `CAP_NET_RAW` before starting the command, and stops the container if any check fails. |
| Credentials | Exactly one of `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`, passed as an environment variable, and only for `plan` and `run`. Agent-written tests run with a minimal environment and no readable credential path (`scripts/contained_test_shell.py`). |
| Test execution | The Tester's command runs through the contained shell as uid 65534, under the network rules above, and is recorded in `hook-audit/test-containment-log.jsonl`. |

`scripts/run-orchestration.sh verify` checks these boundaries inside the real run container: 17 required checks plus informational ones.

**Why a container per run rather than per role:** a container per role would require giving the orchestrator the Docker socket, which is deliberately denied. So the boundary is per run, and per-role limits come from tool grants and hooks (ADR-008).

## 5. Data flow

| Stage | In | Out |
|---|---|---|
| Plan | Task file; repository; retrieval results | `plan.md`; `run.json` (plan hash, file list, limits); `events.jsonl` |
| Approve | Human decision | `approval.json`; `plan_approved` event |
| Run | Approved plan and files | Edits to the approved files in the working tree; per-session prompt, transcript and stderr; `mcp-audit/` and `hook-audit/` logs; `review_result` and `test_result` events |
| Record | Project Manager summary | `task-outcome/<task_id>` in MCP storage, read back by the orchestrator into `run.json` `outcome_record` |
| Finish | Terminal status | `run_<status>` event. On `escalated` or `failed` after file changes: a `rollback` event, with recovery data kept in `<runs>/.rollback/<run-id>`. |
| Evaluate | Run directory | 13-check report (costs, tokens, checks) |

**Rollback** (`docs/capstone/runbook.md` §7):
- **Which runs:** only runs that end `escalated` or `failed` after changing files. Retries within a run (REJECT or FAIL) and completed runs are never rolled back.
- **Baseline and scope:** taken after approval and before the first Implementer session. Only the paths the run changed are restored.
- **Conflicting changes are preserved.** A path edited after the session that last changed it is left alone and recorded as a `conflict`, not overwritten. The run's own last version of each restored path is saved first.
- **Recovery data** in `<runs>/.rollback/<run-id>`:
  - kept after any rollback, for manual removal;
  - removed automatically after a completed run, or after an escalated or failed run that changed no files.

Preserved runs are copied into `eval/capstone/evidence/<run-id>/` with SHA-256 manifests.

## 6. MCP tools, storage, memory and retrieval

Two MCP servers (`mcp-servers/storage`, `mcp-servers/retrieval`) authorize every call on `AGENT_ROLE` against `allow-list.json`, and audit every call to the run's `mcp-audit/` directory (ADR-007).

**Storage:**
- A SQLite store in the runs directory: `write_entry`, `read_entry`, `list_entries`, `update_entry`, `delete_entry`, `audit_read`.
- No role is granted `update_entry` or `delete_entry`.
- The Project Manager writes the outcome record. The orchestrator alone reads it back (`read_entry`).

**Retrieval:**
- `retrieve(query, top_k)` searches `mcp-servers/retrieval/corpus.json` plus the chunked `.memory/reference/` documents.
- **Method:** vector search (all-MiniLM-L6-v2 with sqlite-vec, similarity threshold 0.65), falling back to FTS5/BM25 keyword search.
- **Classification:** each result carries its classification (`public`, `internal`, `confidential`). Every granted role has the `internal` ceiling; more sensitive results are withheld and audited.

**Memory** (`docs/module3/memory-architecture.md`, ADR-006):

| Layer | What it holds | Who can change it |
|---|---|---|
| Project memory (`.memory/project/`) | Decisions and current state | Claude may write it |
| Knowledge (`.memory/knowledge/`) | Coding standards and handoff templates | Human-owned; read-only to Claude and mounted read-only in runs |
| Reference (`.memory/reference/`) | Lessons, indexed for retrieval | Read-only; mounted read-only in runs |

The memory document also explains what belongs in **prompt** (agent definitions, CLAUDE.md, the Tester command rules), what belongs in **context** (task, approved plan, retrieved documents), and what belongs in **memory**.

**Evidence:**
- Vector retrieval in the real MCP server process is **[Live]** in the host check `retrieval_vector_mode`.
- Every agent retrieval in recorded runs used keyword fallback. Vector retrieval inside an agent session is **not demonstrated**.
- Citation of retrieved document ids is documented but **not enforced**.

## 7. CI/CD integration

`.github/workflows/ci.yml` runs on pushes and pull requests. Branch protection on `main` requires three checks.

**Required checks:**

| Check | What it runs |
|---|---|
| **Policy Test Suite** | `eval/test_policy.py` in the course image |
| **Evaluation Harness** | Its gating step runs seven deterministic suites (`test_deterministic.py`, `test_deterministic_router.py`, `test_deterministic_step.py`, `test_deterministic_dependency_audit.py`, `test_orchestration.py`, `test_orchestrated_run_evaluator.py`, `test_capstone_rubric_scorer.py`). These use fake model binaries and preserved evidence, and make no model or network calls. On documentation-only changes it reports a skip notice. |
| **Pipeline Integrity Check** | `scripts/check-pipeline-integrity.py`: fails if the gating jobs are removed or made non-blocking |

**Other jobs:**

| Job | Behaviour |
|---|---|
| **Governed File Check** | Gating whenever governed files change; not a required check |
| **Advisory Code Review** | `scripts/run-reviewer.py` runs the read-only `marketradar-code-reviewer` agent, a model-backed `claude -p` session, when `ANTHROPIC_API_KEY` is configured. When credentials are unavailable, the job reports that it did not perform a review. |
| **Rubric evaluation step** (advisory, inside Evaluation Harness) | The Module 3 rubric suite on recorded Module 3 evidence, behind its own deterministic pre-check. The judge runs when the pre-check passes. |
| **Audit Trail** | Collects every job's reports into one summary |

**Recorded CI verification (PR #9).** In [CI run #34](https://github.com/htrillo95/marketradar-agentic-harness-cicd/actions/runs/49437319882), commit `7ae0e74`, the gating checks passed, the advisory rubric scored 12/12, and the advisory reviewer ran successfully. This attempt recorded one MCP action and no authorization denials. The audit trail and job reports are attached to the run.

**Gating vs advisory:** a step gates only if it is deterministic and stable; model-backed steps are advisory (`docs/ci-step-design.md`).

**CI does not run the governed orchestration pipeline:** there is no plan, approval or run in CI. Those need a credential and a human approval, so they happen on the operator's host. The only model-backed agent CI can invoke is the advisory reviewer above.

## 8. Governance enforcement

The governance policy (`docs/governance-policy.md`, v1.9.3; ADR-009) is enforced by configuration and code, not only by documentation:

1. **Tool grants per role:** `ROLE_PROFILES`, `--permission-mode dontAsk`, explicit deny lists, and deny rules on protected paths.
2. **PreToolUse hooks** (`.claude/settings.json`):
   - `enforce_bash_scope.py`: the Tester's exact command;
   - `enforce_approval_gate.py`: no agent-recorded approvals;
   - `enforce_skill_scope.py`: skill activation by role.
3. **MCP allow-lists** per role, with server-side audit logs.
4. **Orchestrator checks after each session:** file scope, Tester command and containment record, verdict and result parsing (fail closed), budget stops, and automatic rollback.
5. **The container boundary** (§4).
6. **CI gates** (§7): policy tests, the evaluation harness and the pipeline integrity check.

**Live evidence:** in MR-CAP-002 the Tester piped its test command and nothing stopped it at runtime; the evaluator caught it afterwards (10/13). After the hook and orchestrator controls were added, the same kind of deviation was **denied before running and escalated** in MR-CAP-003 and MR-CAP-004. Three later runs scored 13/13 (`docs/calibration-log.md`, "Capstone tool-evolution drill").

## 9. What is demonstrated, tested or unverified

| Capability | Status |
|---|---|
| Plan approval gate; run refused before approval | **[Live]**: every run; `implementation_refused` in MR-CAP-001 |
| Complete five-role runs with review, 13/13 | **[Live]**: MR-CAP-005, MR-CAP-006, CAP-HO-01. The last two ran in the dedicated container. |
| Unauthorized Tester command denied and escalated | **[Live]**: MR-CAP-003, MR-CAP-004 |
| Contained tests (uid 65534, loopback only; DNS and external network blocked) | **[Live]**: MR-CAP-006, CAP-HO-01; host check 17/17 |
| Tester FAIL retried, escalation at the attempt limit, verified rollback | **[Live]**: controlled drill C7-DRILL-01 |
| Review REJECT routing; scope escalation and its rollback; budget stop; partial or failed rollback | **[Tested]** only (`eval/test_orchestration.py`) |
| Step timeout (900 s) | **[Unverified]**: configured; no test or live case |
| Vector retrieval inside an agent session | **Not demonstrated**; backend verified by the host check |

## 10. Limitations and deployment considerations

**Current limitations:**
- **File scope is checked after the fact, not prevented.** Edit and Write aren't restricted by path. Git-ignored and outside-repository paths aren't covered by the snapshot or the rollback.
- **The Docker Desktop file-sharing limitation (E-4):** the contained test user can write the mounted workspace.
- **Claude processes keep general internet access.** Only the test user is network-blocked (E-3).
- **One run at a time per checkout.** Snapshots compare a shared workspace.
- **Monitoring is manual and per run** (`docs/capstone/runbook.md`).
- **The Code Reviewer stage is optional in code** and required only by an acceptance rule (AC-14).
- **Branch protection exempts administrators.**

**What a real deployment would change:**
- **A Linux Docker host.** Proposed: native bind-mount ownership and permissions *may* stop the contained test user writing the workspace, closing E-4. This hasn't been tested and would need verification with `tests_cannot_write_workspace`.
- An **egress allow-list** for the Claude processes.
- **Short-lived, scoped credentials**, issued per run.
- **Separate checkouts or worktree support** for parallel runs.
- **Continuous monitoring and alerting** on `run.json` and `events.jsonl`, in place of manual inspection.
- **Admin enforcement on branch protection.**

The system was built and measured on one maintainer's machine (macOS, Docker Desktop) against the real MarketRadar codebase. It hasn't been deployed as a shared service.

## 11. Evidence references

| Area | Source |
|---|---|
| Specification, acceptance criteria, gaps | `docs/capstone/workflow-spec.md` |
| Diagrams; grants and routing | `docs/orchestration-diagram.md`; `docs/routing-and-tool-grant-map.md` |
| Orchestrator, launcher, container | `scripts/orchestrate.py`; `scripts/run-orchestration.sh`; `scripts/orchestration-entrypoint.sh`; `scripts/contained_test_shell.py` |
| Hooks | `.claude/settings.json`; `scripts/enforce_bash_scope.py`, `enforce_approval_gate.py`, `enforce_skill_scope.py` |
| MCP | `mcp-servers/storage/`, `mcp-servers/retrieval/` (`server.py`, `allow-list.json`, `schema.json`) |
| Memory | `.memory/`; `docs/module3/memory-architecture.md` |
| Step classification | `docs/step-classification.md` |
| CI | `.github/workflows/ci.yml`; `docs/ci-step-design.md`; `scripts/check-pipeline-integrity.py` |
| Governance | `docs/governance-policy.md`; ADR-007, ADR-008, ADR-009 |
| Boundary verification | `scripts/verify_execution_boundary.py`; `docs/capstone/execution-boundary-verification.md`; `docs/capstone/host-evidence/` |
| Live runs | `eval/capstone/evidence/` (MR-CAP-001 to 006, CAP-HO-01, C7-DRILL-01), with manifests; `eval/capstone/README.md` |
| Tests | `eval/test_orchestration.py`, `eval/test_orchestrated_run_evaluator.py`, `eval/test_policy.py` |
| Operations | `docs/capstone/runbook.md` |
