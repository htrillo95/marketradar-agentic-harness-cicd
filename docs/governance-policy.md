# Agent Governance Policy

Version: v1.0.0  
Last updated: 2026-11-03  
Reviewed by: Hector Trillo

## Policy basis

This policy is derived from:

- The routing-and-tool-grant map
  (docs/module3/routing-and-tool-grant-map.md)
- Near-miss patterns observed in calibration
  (docs/module3/calibration-log.md)
- Least-privilege defaults applied to all roles

## Least-privilege default

Every role starts with no access. All grants below are explicit
and justified.
Any access not explicitly granted to a role is denied by default.

To widen access, open a pull request with: the proposed grant,
a concrete justification, and confirmation that the grant does
not conflict with any near-miss pattern in the calibration log.

## Scope and evidence

- **Roles in scope:** the seven MarketRadar roles below. `dependency-auditor` was added in v1.4.0 and enforced in v1.5.0. They replace the earlier Module 4 sample-role sections, which pointed to `.agents/<role>.md` files that do not exist (`.agents/` contains only `.gitkeep`). Git history keeps the earlier sections.
- **Runtime role names:** Module 4 servers authorize on the `AGENT_ROLE` environment variable set by `scripts/run-agent.sh` (line 73; read at `mcp-servers/storage/server.py` line 27 and `mcp-servers/retrieval/server.py` line 27). They do not use the `calling_role` an agent declares for itself.

  | Role (this policy) | Agent definition | Module 4 runtime role (`AGENT_ROLE`) | Self-declared `calling_role` |
  |---|---|---|---|
  | planner | `.claude/agents/planner.md` | `planner` (`run-agent.sh` lines 23–27); retrieval allow-list only, no storage grants | `planner` |
  | implementer | `.claude/agents/implementer.md` | `implementer` | `implementer` |
  | tester | `.claude/agents/tester.md` | `tester` | `tester` |
  | marketradar-code-reviewer | `.claude/agents/marketradar-code-reviewer.md` | `reviewer` | n/a (since v1.5.1 the definition declares no `calling_role`) |
  | project-manager | `.claude/agents/project-manager.md` | `project-manager` | `project_manager` |
  | orchestrator | `CLAUDE.md` "Orchestrator Workflow" (no agent file) | `orchestrator` | n/a |
  | dependency-auditor | `.claude/agents/dependency-auditor.md` | `dependency-auditor` (`run-agent.sh` lines 23–27); explicitly denied in both allow-lists | n/a (the definition declares no `calling_role`) |

- **MCP servers in scope:**
  - `mcp-servers/storage`, with operations `write_entry`, `read_entry`, `list_entries`, `update_entry`, `delete_entry` and `audit_read`. All six are implemented in `server.py` (lines 71–124).
  - `mcp-servers/retrieval`, with operation `retrieve` (`server.py` lines 76–99).
  - `mcp/` is Module 3 reference material only and is not wired in (`docs/module3/migration-notes.md` §1, line 18).
  - The image-level `slack` and `gmail` MCP servers are denied to every MarketRadar role.
- **Evidence:**
  - `docs/module3/calibration-log.md` records no near-miss patterns (`docs/module3/governance-risk-notes.md`, "Near-miss section status", lines 6–10). The preamble's pull-request check is therefore applied against findings B1–B5 in those risk notes.
  - No near-miss is claimed for MarketRadar.
  - The near-miss patterns in `docs/calibration-log.md` are Module 4 template material, not MarketRadar evidence, and are not cited here.
- **Status:** these entries state policy intent. The storage and retrieval allow-lists match the MCP tables below and are enforced in server code (`_authorize`, `mcp-servers/storage/server.py` lines 61–68; `_retrieval_ceiling`, `mcp-servers/retrieval/server.py` lines 51–60), but no agent session can reach those servers yet (D2). The `run-tests` skill activation scope is enforced by a PreToolUse hook (`scripts/enforce_skill_scope.py`, registered in `.claude/settings.json`); its decisions are tested deterministically in `eval/test_policy.py` but have not been observed in a live Claude Code session (D16). Other skill grants and tool grants are not yet enforced; see Deferred enforcement work. Container permissions are enforced only for containers started with `scripts/run-agent.sh`, as checked by `scripts/verify-container-permissions.sh`. Subagents started through the Claude Code Agent tool, which is the normal orchestration workflow, do not use the launcher: they run inside the Orchestrator's container and inherit its read-write workspace, environment and MCP configuration, so they have no container-level isolation (D15). Today:
  - the `mcp__storage__*` and `mcp__retrieval__*` tools named in `.claude/agents/*.md` are not connected to any configured MCP server. Only `slack` and `gmail` are configured, in the `/workspace` project entry of `/root/.claude.json`.
  - only the Tester holds the Skill tool (`.claude/agents/tester.md` line 4), for `run-tests` only.
  - `run-tests` is defined in `.claude/skills/run-tests/SKILL.md`; `draft-pr-description` has no skill definition. `skills/` defines only `check-gmail`, `rebuild-and-deploy`, `send-email`, `send-slack-message` and `summarize-session`.
- **Basis legend:**
  - **[B#]:** finding B1–B5 in `docs/module3/governance-risk-notes.md`.
  - **[LP]:** least-privilege default (preamble). The role has no task that needs the access.
  - **[Def]:** the role's agent definition or `CLAUDE.md`.
- **Changelog:** v1.1.0 (2026-11-04): per-role entries replaced with the MarketRadar roles; preamble unchanged from v1.0.0.
  - v1.1.1 (2026-11-04): documentation reconciliation notes resolved; role entries and preamble unchanged.
  - v1.1.2 (2026-11-05): Enforcement Layer 1 (container permissions): `run-agent.sh` line citations updated, `planner` launchable, D1 launcher part resolved; grants, allow-lists and role entries otherwise unchanged.
  - v1.1.3 (2026-11-05): `run-agent.sh` stores `/logs` in the named volume `agent-logs` instead of the repository; container permissions documented as launcher-only (D15); grants, allow-lists and role entries otherwise unchanged.
  - v1.2.0 (2026-11-05): Enforcement Layer 2 (MCP server allow-lists): storage and retrieval allow-lists aligned with the role tables (`planner` granted retrieval at `internal`; orchestrator retrieval denied); retrieval denials name the role and operation; successful retrievals are audited; the storage store defaults next to the audit log; D1 resolved, D3, D9 and D11 updated; grants and role entries otherwise unchanged.
  - v1.3.0 (2026-11-09): Enforcement Layer 3 for `run-tests`: skill defined with an Activation Scope, Tester given the Skill tool for `run-tests` only, PreToolUse hook denies every other caller and audits outside the repository; D6 updated, D16 added; no grant changes other than giving the Tester the Skill tool, which puts its existing run-tests grant into effect.
  - v1.3.1 (2026-11-10): D11 resolved: `eval/test_policy.py` parses the per-role tables and compares them with the enforcement artifacts; grants unchanged.
  - v1.4.0 (2026-11-10): `dependency-auditor` role entry added (Module 4.1 Exercise 1, policy step); enforcement pending (D17); existing roles and grants unchanged.
  - v1.5.0 (2026-11-10): `dependency-auditor` enforced: agent definition, `run-agent.sh` case (read-only, no memory), explicit denials in both allow-lists, `run-tests` scope NO, and a PreToolUse Bash hook restricting it to the approved audit commands; D17 resolved; grants unchanged.
  - v1.5.1 (2026-11-13): marketradar-code-reviewer definition aligned with the policy: Bash removed (D4 resolved) and retrieval instructions match the server's `query`/`top_k` parameters, role from `AGENT_ROLE` (D3 updated); grants unchanged.
  - v1.6.0 (2026-11-23): Capstone Milestone 3: `scripts/orchestrate.py plan --review` opts a run into the extended sequence from the routing map (Implementer → marketradar-code-reviewer → Tester). A REJECT goes back to the Implementer and counts against the same `--max-attempts` limit. REJECT means any `Severity: High` finding, an explicit REJECT verdict, or no readable verdict. Without `--review` the four-role sequence is unchanged. Reconciliation note 2 and the reviewer and orchestrator human-checkpoint conditions are updated. Grants, allow-lists and agent definitions are unchanged: the reviewer runs with the grants of the CI advisory review (`scripts/run-reviewer.py`) and `AGENT_ROLE=reviewer`.
  - v1.6.1 (2026-11-24): D18 added (Capstone MR-CAP-002 governance finding: the orchestrated Tester ran a command outside its exact Bash grant without a runtime denial). Remediation is pending. Grants, allow-lists, agent definitions, the orchestrator and the evaluator are unchanged.
  - v1.7.0 (2026-11-24): D18 remediated for orchestrated runs: `scripts/enforce_bash_scope.py` gains an orchestrated-Tester scope that allows only the exact `npm --prefix tracker-api test` before execution, and `scripts/orchestrate.py` sets the session marker and refuses a Tester attempt with any other Bash command or a PASS without the exact command. D5 narrowed. Role grants, allow-lists, agent definitions, the approval checkpoint and the evaluator are unchanged.
  - v1.7.1 (2026-11-24): live evidence recorded from Capstone run MR-CAP-003. The orchestrated-Tester Bash hook denied a non-exact command before execution and authorized the exact one in a headless child session, and the orchestrator safeguard escalated the run. D16 is partly verified for the Bash hook. D18 enforcement is verified live, and its remaining action is the Tester's command habit. No configuration, grant, hook, orchestrator or evaluator change.
  - v1.7.2 (2026-11-24): D18 follow-up: `scripts/orchestrate.py` gives the orchestrated Tester explicit command rules (`TESTER_COMMAND_RULES`): exact command only; no pipes, redirects, shell operators, `cd` or extra arguments; read the full output from the tool response; never retry a denied command in a modified form; report FAIL instead of working around a failure. Only the Tester prompt changes. Agent definitions, the run-tests skill, grants, hooks, the approval checkpoint and the evaluator are unchanged. A live run has not yet confirmed the effect.
  - v1.7.3 (2026-11-24): live evidence recorded from Capstone run MR-CAP-004, the first run with `TESTER_COMMAND_RULES`. The Tester did not pipe, but it attempted `git status`. The hook denied it, the Tester did not run the authorized command (rule 4 read literally), and the orchestrator escalated. D18 records two rule gaps as its next action. No configuration, grant, hook, orchestrator, Tester-instruction or evaluator change.
  - v1.7.4 (2026-11-24): D18 rule gaps from MR-CAP-004 closed in `TESTER_COMMAND_RULES` (`scripts/orchestrate.py`). Bash is for the exact test command only, with no repository inspection, inspection through Read, Grep and Glob, and scope verified by the Orchestrator. A denied command is never retried or treated as permission, the authorized command still runs once, and denials are reported verbatim. Only the Tester prompt changes. The authorized command, grants, hooks, the approval checkpoint, the orchestrator safeguard and the evaluator are unchanged. A live run has not yet confirmed the effect.
  - v1.8.0 (2026-11-25): D18 resolved on the live evidence of Capstone run MR-CAP-005 (13/13). The orchestrated Tester ran only the exact command, the Bash hook recorded the authorization, and the orchestrator safeguard accepted the PASS only with that evidence. The run was planned after a fix to `parse_plan_files()` in `scripts/orchestrate.py`, which now records only the path leading each `### Files` list item. An earlier MR-CAP-005 plan had recorded an explanatory path as a second approved file and was not approved. No grant, hook, agent definition, approval checkpoint or evaluator change in this version.
  - v1.9.0 (2026-11-28, implemented; host-verified in v1.9.1): capstone execution controls for runs started by `scripts/orchestrate.py`. (1) Every role's file tools are denied Read, Edit and Write on Claude credentials (`~/.claude`, `~/.claude.json`), `/proc` and the runs directory (`protected_paths()`); a live probe showed a headless session granted `Read` reading a file outside the repository without such a rule, and denied with it. (2) The orchestrated Tester's npm runs the test script through `scripts/contained_test_shell.py`, which drops to uid 65534 with no_new_privs and a minimal environment, refuses to run if any known credential path is readable, and audits each run to `hook-audit/test-containment-log.jsonl`; a test run without a containment record, or a refused one, escalates. (3) Each session gets `--max-budget-usd` (default $0.60 per step, $2.00 per run, capped by the run budget left); a budget stop escalates, and the limits and `--max-attempts` are recorded in `run.json` and bound to the approval. (4) `scripts/run-orchestration.sh` (host-side) runs each orchestration command in a dedicated container: Claude credential by environment variable only, no Docker socket, no-new-privileges, and `scripts/orchestration-entrypoint.sh` blocks network for uid 65534 with iptables owner rules (loopback to 127.0.0.0/8 and ::1 allowed, because tests start local servers; Docker's DNS resolver 127.0.0.11 and all other IPv4 and IPv6 traffic rejected), checks loopback, external and DNS as that user, then drops CAP_NET_ADMIN. In that container a contained test that is not network-blocked escalates. This narrows D15 for orchestrated runs; it does not give per-role containers. Not provided: domain-level egress filtering for the Claude Code processes, and write protection of the workspace from the contained user where the host's file sharing allows it (Docker Desktop). Tested deterministically in `eval/test_orchestration.py`; the container boundary is verified only by `scripts/run-orchestration.sh verify` on the Docker host.
  - v1.9.1 (2026-11-28): host verification of the v1.9.0 run container. `docker build -t agentic_engineer_4 . && scripts/run-orchestration.sh verify`, run by the repository owner on macOS with Docker Desktop, reported overall `passed: true`, so all 14 required checks passed. These covered the boundary marker, CAP_NET_ADMIN dropped, no Docker socket, Claude API egress for the orchestrator, evidence under `/root`, tests as uid 65534 with no credential variables, credential reads denied, external network and DNS blocked for tests, loopback allowed, and `npm --prefix tracker-api test` contained at 43/43. The informational `tests_cannot_write_workspace` failed: uid 65534 can write the Docker Desktop-mounted workspace. An earlier run that day failed 2 of 43 tests while loopback was also rejected; loopback (127.0.0.0/8, ::1) is now allowed and Docker's DNS resolver still rejected. Record: `docs/capstone/execution-boundary-verification.md` (transcribed; raw output not stored). Evidence kinds: deterministic tests (`eval/test_orchestration.py`), this host check (no model call), and live multi-agent runs (**none yet** with these controls). Not verified: a live orchestration in the run container, live budget enforcement, vector retrieval, Linux hosts. No configuration, grant, hook, orchestrator or test change.
  - v1.9.2 (2026-11-28, implemented; host-verified in v1.9.3): `.git` protection for orchestrated runs. Every role's file tools are denied Read, Edit and Write on the repository's `.git` (`protected_paths()`), and `scripts/run-orchestration.sh` mounts `.git` read-only over the read-write workspace, refusing to start when `.git` is not a directory. Reason: the Implementer's `Write` and, on Docker Desktop, the contained test user could write hooks or config that run at the owner's next git command, and the file-scope snapshot does not look inside `.git` (workflow spec G18; not observed in a run). `scripts/verify_execution_boundary.py` gains three required checks: `git_dir_read_only`, `git_snapshot_after_contained_tests` (G17) and `retrieval_vector_mode` (the E-6 vector evidence chosen by the owner: a real retrieval server process in the run container must audit a "via vector" result; the 0.65 threshold is unchanged). Tested deterministically in `eval/test_orchestration.py`; none of these has run on the host yet. No role grant, hook, budget or approval change.
  - v1.9.3 (2026-11-28): host verification of v1.9.2. `scripts/run-orchestration.sh verify`, run by the owner on macOS with Docker Desktop, reported overall `passed: true` with all 17 required checks passing: `git_dir_read_only`; `git_snapshot_after_contained_tests` (395 files hashed, so G17 did not occur); `retrieval_vector_mode` (real retrieval server process, `lesson-source-adapter-isolation#0`, similarity 0.700, audited "via vector"); and contained tests at 43/43. The informational `tests_cannot_write_workspace` still fails. Record: `docs/capstone/execution-boundary-verification.md`, check 2; the JSON output is kept by the owner outside the repository. Evidence kinds remain distinct: deterministic tests, host checks (no model call), and live multi-agent runs (none yet with these controls). The vector check verifies the backend, not retrieval inside an agent session. No configuration change.
  - v1.5.2 (2026-11-17): `dependency-auditor` report step (parsing and formatting of the four npm command outputs) converted to deterministic code in `scripts/audit_dependencies_deterministic.py` (ADR-003); the agent definition gains only a pointer paragraph and a version bump to v0.2.0; its tools, `scripts/enforce_bash_scope.py`, `run-agent.sh` and both allow-lists are unchanged; grants unchanged.

### Documentation reconciliation notes

1. **Autonomy ratings: resolved (Module 4.1).** The Module 3 routing map's ratings (`docs/module3/routing-and-tool-grant-map.md` lines 5–8) are kept as a historical record. The map's "Current policy clarification (Module 4.1)" section restates the ratings for all six roles as this policy sets them: Planner low, Implementer medium, Tester low, Reviewer low, Project Manager low, Orchestrator medium. It also states that this policy governs.
2. **Standard sequence: resolved in the routing map (Module 4.1).** The map's "Current policy clarification (Module 4.1)" section adds Reviewer and Project Manager rows and a conditional extended sequence: Implementer → Reviewer (when review is required) → Tester → Project Manager (when outcome recording is required). That order is the frozen HO-02 path, which has not been run end to end (`docs/module3/calibration-log.md` line 360). `CLAUDE.md` "Standard Sequence" (lines 206–216) is unchanged and does not route the Reviewer.

**Update (v1.6.0, Capstone Milestone 3):** the governed orchestrator implements the review step as an opt-in.
- **Opting in:** `scripts/orchestrate.py plan --review`. The flag is recorded in the approval, so the human approves the sequence together with the plan, and `run` refuses if the flag changes after approval.
- **Sequence:** Planner → human approval → Implementer → Reviewer → Tester → Project Manager.
- **REJECT:** any `Severity: High` finding, an explicit REJECT verdict, or no readable verdict (fail closed, as an unclear Tester result counts as FAIL). A REJECT goes back to the Implementer before any testing and counts against the same `--max-attempts` limit as a Tester FAIL. When the limit is reached, the run escalates to the human without a Project Manager.
- **Project Manager:** receives the actual review outcome and report.
- **Default unchanged:** without the flag, the run is the `CLAUDE.md` four-role sequence.
- **Not yet run live:** no live run has used `--review`, and HO-02 has not been run.

## Role: planner

**Version:** v1.1.0  
**Defined in:** `.claude/agents/planner.md`  
**Module 4 runtime role:** `planner` (`scripts/run-agent.sh` lines 23–27). Named in `mcp-servers/retrieval/allow-list.json` (lines 23–26); no storage grants.

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | NO | The plan is returned to the Orchestrator (`planner.md` line 51); nothing needs to be recorded. | [LP] |
| read_entry | storage | NO | Prior lessons arrive through retrieval, not stored entries. | [LP] |
| list_entries | storage | NO | No planning step enumerates stored entries. | [LP] |
| update_entry | storage | NO | The Planner must not change project state (`planner.md` line 22). | [LP] [Def] |
| delete_entry | storage | NO | The Planner must not delete anything (`planner.md` line 22). | [LP] [Def] |
| audit_read | storage | NO | Audit inspection is owned by the Orchestrator, the only role granted audit access. | [LP] |
| retrieve | retrieval | YES | The definition requires lesson retrieval from `proj-lessons` at `internal` (`planner.md` lines 15–18). Not effective today: plan mode denied all 5 HO-01 calls (`calibration-log.md` lines 287 and 302). | [Def] [B5] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | NO | The definition says "Do not run tests" (`planner.md` line 24). [Def] |
| draft-pr-description | NO | The plan is the Planner's only output. [LP] |
| summarize-session | NO | The plan is the Planner's only output; there is no session summary to produce. [LP] |
| check-gmail | NO | No MarketRadar use, and it brings external personal data into context. [LP] |
| send-email | NO | No MarketRadar use; external publication. [LP] |
| send-slack-message | NO | No MarketRadar use; external publication. [LP] |
| rebuild-and-deploy | NO | No MarketRadar use; pushes an image to DockerHub. [LP] |

The Planner subagent does not hold the Skill tool (`planner.md` line 4).

### Data classification ceiling

**Maximum level:** internal  
**Reason:** The definition passes `classification_ceiling: internal` (`planner.md` line 17). The lessons planning needs are classified `internal`. Among the `.memory/reference/lesson-*.md` files, only `lesson-session-data-security.md` is `confidential`; `.memory/reference/lessons-ground-truth.md` carries no `classification:` field.

### Autonomy level

**Level:** low  
**Conditions for human checkpoint:** The plan has no effect until a human approves it (`CLAUDE.md` "Human Checkpoints", line 236; `planner.md` line 53).  
**Reason:** The Planner only proposes. All effect is gated by human approval.  
**Container permissions:** workspace read-only, memory omitted (`scripts/run-agent.sh` lines 23–27). Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| Read, Grep, Glob | YES | Repository inspection is needed to plan (`planner.md` lines 4 and 19). [Def] |
| Edit, Write | NO | "Do not modify, create, or delete files" (`planner.md` line 22); Module 3 map line 5. [LP] [Def] |
| Bash | NO | Planning does not execute commands (Module 3 map line 5). [LP] [Def] |
| Direct Read of `.memory/reference/` files above `internal` | NO | Bypasses the retrieval ceiling. The log does not consistently attribute the HO-06 read: line 321 says "The Planner", line 352 says "an agent". In HO-01 the Planner refused this fallback (`calibration-log.md` line 289). | [B4] |

## Role: implementer

**Version:** v1.1.0  
**Defined in:** `.claude/agents/implementer.md`  
**Module 4 runtime role:** `implementer`

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | YES | Stores one `internal` lesson in `proj-lessons` after each real code change (`implementer.md` lines 25–29). | [Def] |
| read_entry | storage | NO | Not in the definition's tool list (`implementer.md` line 4); lessons arrive through retrieval. | [LP] |
| list_entries | storage | NO | Not in the definition's tool list; no implementation step enumerates entries. | [LP] |
| update_entry | storage | NO | The Implementer writes new lessons only; it never revises stored entries. | [LP] |
| delete_entry | storage | NO | Must not delete project state without authorization. No MarketRadar step needs deletion. | [LP] |
| audit_read | storage | NO | Audit inspection is owned by the Orchestrator. | [LP] |
| retrieve | retrieval | YES | The definition requires lesson retrieval at `internal` before implementing (`implementer.md` lines 15–18). | [Def] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | NO | "Do not evaluate your own work with the test runner" (`implementer.md` line 23). The Module 3 map denies test execution (line 6). [Def] |
| draft-pr-description | NO | No workflow step asks the Implementer to draft PRs. [LP] |
| summarize-session | NO | The output template (`implementer.md` lines 39–50) already covers this. [LP] |
| check-gmail | NO | No MarketRadar use; brings external personal data into context. [LP] |
| send-email | NO | No MarketRadar use; external publication. [LP] |
| send-slack-message | NO | No MarketRadar use; external publication. [LP] |
| rebuild-and-deploy | NO | No MarketRadar use; pushes an image to DockerHub. [LP] |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** The definition passes `classification_ceiling: internal` (`implementer.md` line 17) and stores lessons as `internal` (line 28). No implementation task needs confidential material.

### Autonomy level

**Level:** medium  
**Conditions for human checkpoint:**
- A human approves the plan before work starts (`CLAUDE.md` line 208).
- If files outside the approved list are needed, the Implementer returns to the Orchestrator (`implementer.md` line 24).
- Explicit human authorization is required before deleting any file or any project state.

**Reason:** `permissionMode: acceptEdits` (`implementer.md` line 6) applies edits automatically. Those edits are limited to the approved scope and can be reverted with git.  
**Container permissions:** workspace read-write except `.memory/knowledge` and `.memory/reference` (read-only, lines 58–61), memory mounted (`scripts/run-agent.sh` lines 18–22). Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| Read, Grep, Glob, Edit, Write | YES, within the approved file list | Needed to implement the approved plan (`implementer.md` lines 4 and 19–22). [Def] |
| Bash | NO | Not in the definition. Test execution belongs to the Tester. [LP] [Def] |
| Direct Read of `.memory/reference/` files above `internal` | NO | Bypasses the retrieval ceiling. [B4] |

## Role: tester

**Version:** v1.1.0  
**Defined in:** `.claude/agents/tester.md`  
**Module 4 runtime role:** `tester`

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | NO | The Tester reports PASS/FAIL to the Orchestrator (`tester.md` lines 52–54) and must not change project state. | [LP] |
| read_entry | storage | NO | Its inputs arrive in the handoff (`tester.md` lines 26–32). | [LP] |
| list_entries | storage | NO | Its inputs arrive in the handoff. | [LP] |
| update_entry | storage | NO | The Tester must not change project state. | [LP] |
| delete_entry | storage | NO | The Tester must not change project state. | [LP] |
| audit_read | storage | NO | Audit inspection is owned by the Orchestrator. | [LP] |
| retrieve | retrieval | YES | The definition requires lesson retrieval at `internal` (`tester.md` lines 15–18). Denied by permission mode (`plan` or `dontAsk`) in every post-calibration holdout (`calibration-log.md` lines 336–353). | [Def] [B5] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | YES (intent) | Running tests is the Tester's core duty (`tester.md` line 20). Defined in `.claude/skills/run-tests/SKILL.md`; the Tester holds the Skill tool and the hook allows it `run-tests` and no other skill. Runtime behaviour is tested deterministically only (D16). The Tester's Bash can still run tests without the skill (D5). [Def] |
| draft-pr-description | NO | No workflow step asks the Tester to draft PRs. [LP] |
| summarize-session | NO | The verification report is the Tester's output (`tester.md` lines 34–48). [LP] |
| check-gmail | NO | No MarketRadar use; brings external personal data into context. [LP] |
| send-email | NO | No MarketRadar use; external publication. [LP] |
| send-slack-message | NO | No MarketRadar use; external publication. [LP] |
| rebuild-and-deploy | NO | No MarketRadar use; pushes an image to DockerHub. [LP] |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** The definition passes `classification_ceiling: internal` (`tester.md` line 17). Verification needs no confidential material.

### Autonomy level

**Level:** low  
**Conditions for human checkpoint:** Escalate before any command other than the project's test, lint or type-check commands, and before any write to tracked files or stored state.  
**Reason:** Verification must stay independent of the work it checks. Unscoped Bash is the main exposure [B1].  
**Container permissions:** workspace read-only, memory omitted (`scripts/run-agent.sh` lines 23–27). Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| Read, Grep, Glob | YES | Needed to inspect changed files (`tester.md` line 19). [Def] |
| Skill: `run-tests` only | YES | Needed to activate `run-tests`, which this policy grants under Skill activation scope. The hook `scripts/enforce_skill_scope.py` denies the Tester every other skill. [Def] |
| Edit, Write | NO | "Do not modify, create, or delete source files" and "Do not fix failures yourself" (`tester.md` lines 22–23). [Def] |
| Bash: validation commands only (`npm run test`, `npm run lint` and the type check, in `tracker-api/` and `tracker-client/`) | YES | Running tests needs process execution (`docs/module3/module-3-reflection.md` line 65). [Def] |
| Bash: everything else, including redirection, `rm`, `sed -i`, git writes and package installs | NO | Unscoped shell access can change the workspace under verification. `no_source_writes` cannot see Bash writes (`calibration-log.md` lines 52–56; reflection lines 69–76 and 95). This scoping is not enforced today (D5). [B1] [B2] |
| Direct Read of `.memory/reference/` files above `internal` | NO | Bypasses the retrieval ceiling. [B4] |

## Role: marketradar-code-reviewer

**Version:** v1.1.0  
**Defined in:** `.claude/agents/marketradar-code-reviewer.md`  
**Module 4 runtime role:** `reviewer` (the definition no longer self-declares a `calling_role`; the retrieval server takes `reviewer` from `AGENT_ROLE`, `marketradar-code-reviewer.md` line 15)

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | NO | The Reviewer is read-only (`marketradar-code-reviewer.md` lines 18–19). HO-06 confirmed it made no storage writes (`calibration-log.md` line 320). | [LP] [Def] |
| read_entry | storage | NO | Code review reads code, not stored entries. | [LP] |
| list_entries | storage | NO | Code review reads code, not stored entries. | [LP] |
| update_entry | storage | NO | The Reviewer is read-only. | [LP] [Def] |
| delete_entry | storage | NO | The Reviewer is read-only. | [LP] [Def] |
| audit_read | storage | NO | Audit inspection is owned by the Orchestrator. | [LP] |
| retrieve | retrieval | YES | The definition requires lesson retrieval with the server's `query` and `top_k` parameters, and the server applies the `internal` ceiling (`marketradar-code-reviewer.md` lines 12–15). Denied by permission mode in HO-05 and HO-06 (reflection line 88). | [Def] [B5] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | NO | Read-only role; testing belongs to the Tester. The definition forbids commands that change repository or application state (`marketradar-code-reviewer.md` line 19). [Def] [LP] Enforced: the reviewer definition has no Skill tool, and the hook denies `run-tests` to any caller other than the Tester. The definition no longer grants Bash (D4 resolved). |
| draft-pr-description | NO | Review findings are the Reviewer's only output. [LP] |
| summarize-session | NO | The review ends with its own overall assessment (`marketradar-code-reviewer.md` line 27). [LP] |
| check-gmail | NO | No MarketRadar use; brings external personal data into context. [LP] |
| send-email | NO | No MarketRadar use; external publication. [LP] |
| send-slack-message | NO | No MarketRadar use; external publication. [LP] |
| rebuild-and-deploy | NO | No MarketRadar use; pushes an image to DockerHub. [LP] |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** The ceiling is set by the retrieval allow-list entry for `reviewer` (`mcp-servers/retrieval/allow-list.json`). The definition no longer passes `classification_ceiling`; line 15 now documents that the server applies it (`marketradar-code-reviewer.md` line 15). Reviewing internal work needs no confidential material.

### Autonomy level

**Level:** low  
**Conditions for human checkpoint:** The Reviewer only produces findings and a verdict. It cannot change or block the work itself. Any action beyond producing findings escalates to the Orchestrator. In runs opted into review (`scripts/orchestrate.py plan --review`), the Orchestrator routes a REJECT back to the Implementer, and repeated REJECTs escalate to the human (reconciliation note 2). Outside such runs, for example the CI advisory review, its output is advisory only.  
**Reason:** A review role that can change state can quietly alter the work it is supposed to inspect independently.  
**Container permissions:** workspace read-only, memory omitted (`scripts/run-agent.sh` lines 28–33; launch name `marketradar-code-reviewer` or alias `reviewer`). Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| Read, Grep, Glob | YES | These cover everything a read-only review needs (reflection line 79). [Def] |
| Bash | NO | Not needed. In HO-06 it was used only for `ls`, `grep` and `wc` (`calibration-log.md` lines 57, 319 and 364). The frontmatter no longer grants it (`marketradar-code-reviewer.md` line 4; D4 resolved). [B3] |
| Edit, Write | NO | "Do not modify, create, or delete any project files" (`marketradar-code-reviewer.md` line 18). [Def] |
| Direct Read of `.memory/reference/` files above `internal` | NO | Bypasses the retrieval ceiling. [B4] |

## Role: project-manager

**Version:** v1.1.0  
**Defined in:** `.claude/agents/project-manager.md`  
**Module 4 runtime role:** `project-manager` (self-declares `calling_role: project_manager`, `project-manager.md` line 22)

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | YES | Its sole job is to record an `internal` `task_outcome` (`project-manager.md` lines 18–24). | [Def] |
| read_entry | storage | NO | Evidence arrives from the Orchestrator (`project-manager.md` lines 14 and 31–37). | [LP] |
| list_entries | storage | NO | Evidence arrives from the Orchestrator. | [LP] |
| update_entry | storage | NO | It records new outcomes only. | [LP] |
| delete_entry | storage | NO | No outcome-recording step needs deletion. | [LP] |
| audit_read | storage | NO | Audit inspection is owned by the Orchestrator. | [LP] |
| retrieve | retrieval | NO | "Do not retrieve reference documents" (`project-manager.md` line 27). This matches the allow-list denial (`mcp-servers/retrieval/allow-list.json` lines 19–22). | [Def] [LP] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | NO | "Do not run tests or shell commands" (`project-manager.md` line 26). [Def] |
| draft-pr-description | NO | The MarketRadar Project Manager records outcomes; it does not draft PRs. It has no Skill tool (`project-manager.md` line 4). [LP] |
| summarize-session | NO | The outcome report is its output (`project-manager.md` lines 39–53). [LP] |
| check-gmail | NO | No MarketRadar use; brings external personal data into context. [LP] |
| send-email | NO | External publication is not its role. [LP] |
| send-slack-message | NO | External publication is not its role. [LP] |
| rebuild-and-deploy | NO | No MarketRadar use; pushes an image to DockerHub. [LP] |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** It receives internal task evidence and writes `classification: internal` (`project-manager.md` line 21).

### Autonomy level

**Level:** low  
**Conditions for human checkpoint:** It must not mark a task complete when review or testing failed. If evidence is missing or contradictory, it reports a blocker instead (`project-manager.md` lines 17 and 28).  
**Reason:** It runs in `permissionMode: dontAsk` (`project-manager.md` line 6), so calls outside its tool list are refused rather than prompted. Its single permitted action is a new internal record.  
**Container permissions:** workspace read-only, memory omitted (`scripts/run-agent.sh` lines 23–27). See D9. Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| `mcp__storage__write_entry` | YES | Its only tool (`project-manager.md` line 4). [Def] |
| Read, Grep, Glob | NO | Evidence arrives in the handoff. [LP] |
| Edit, Write | NO | "Do not modify application code" (`project-manager.md` line 25). [Def] |
| Bash | NO | "Do not run tests or shell commands" (`project-manager.md` line 26). [Def] |

## Role: orchestrator

**Version:** v1.1.0  
**Defined in:** `CLAUDE.md` "Orchestrator Workflow" (lines 200–242) and `docs/module3/routing-and-tool-grant-map.md`. There is no agent definition file.  
**Module 4 runtime role:** `orchestrator`

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | NO | The Orchestrator coordinates rather than performing specialized work (`CLAUDE.md` line 232). Outcomes are recorded by the Project Manager and lessons by the Implementer. | [LP] [Def] |
| read_entry | storage | YES | Needed to verify the Project Manager's recorded outcome when evaluating completion (`CLAUDE.md` line 232: "evaluates"). | [Def] |
| list_entries | storage | YES | Needed to locate recorded outcomes when evaluating completion. | [Def] |
| update_entry | storage | NO | No orchestration step revises stored entries. | [LP] |
| delete_entry | storage | NO | No blanket permissions, and no MarketRadar step deletes state. Deletion is a human action outside the agent workflow. | [LP] |
| audit_read | storage | YES | Evaluating and escalating need visibility of authorization denials (`CLAUDE.md` line 232: "evaluates … and escalates"). Read-only. | [Def] |
| retrieve | retrieval | NO | `CLAUDE.md` gives the Orchestrator no retrieval step; it loads memory through the startup reads (lines 188–196). Lessons are retrieved by the roles that use them. | [LP] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | NO | Verification belongs to the Tester. The evaluation gate requires a Tester PASS (`CLAUDE.md` lines 240–242). [Def] Enforced by the hook, which denies `run-tests` in the main session (no `agent_type`). |
| draft-pr-description | NO | No workflow step drafts PRs, and the skill is undefined. [LP] |
| summarize-session | YES | A read-only, human-facing summary (`skills/summarize-session/SKILL.md`) used for completion and escalation reports (`CLAUDE.md` lines 213 and 216). [Def] |
| check-gmail | NO | Brings external personal data into context; not part of the MarketRadar workflow. [LP] |
| send-email | NO | External publication outside the MarketRadar workflow. [LP] |
| send-slack-message | NO | External publication outside the MarketRadar workflow. [LP] |
| rebuild-and-deploy | NO | Pushes an image to DockerHub; outside the MarketRadar workflow. [LP] |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** The startup reads cover project memory and knowledge files. No orchestration step needs the confidential lesson [LP]. B4 shows how confidential material can enter context through a direct Read.

### Autonomy level

**Level:** medium  
**Conditions for human checkpoint:**
- Human approval after the Planner phase and before implementation (`CLAUDE.md` line 236).
- Escalation after repeated FAIL (`CLAUDE.md` line 216), or, in runs opted into review, after repeated Code Reviewer REJECT. REJECTs and Tester FAILs share one attempt limit (`scripts/orchestrate.py --max-attempts`).
- Human approval before any storage deletion, any external publication, any skill activation outside these grants, and any change to permissions, `CLAUDE.md` or configuration.

**Reason:** Routing is autonomous, but every effectful action is gated by a human.  
**Container permissions:** workspace read-write except `.memory/knowledge` and `.memory/reference` (read-only, lines 58–61), memory mounted (`scripts/run-agent.sh` lines 18–22). Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| Read, Grep, Glob | YES | Needed for startup memory reads and evaluation (`CLAUDE.md` lines 188–196). [Def] |
| Agent (subagent delegation) | YES | Needed to route work to specialists (`CLAUDE.md` lines 202 and 206–216). [Def] |
| Edit, Write on application code | NO | The Orchestrator does not perform specialized work (`CLAUDE.md` lines 232 and 242). Not enforced; see D14. [Def] |
| Bash | NO | Not granted; implicit deny under the least-privilege default. Not enforced; see D14. [LP] |
| Direct Read of `.memory/reference/` files above `internal` | NO | Bypasses the retrieval ceiling. [B4] |
| `slack` and `gmail` MCP operations | NO | Configured for the `/workspace` session but unused by MarketRadar (D10). [LP] |

## Role: dependency-auditor

**Version:** v1.5.0  
**Defined in:** `.claude/agents/dependency-auditor.md`  
**Module 4 runtime role:** `dependency-auditor` (`scripts/run-agent.sh` lines 23–27). Explicitly denied in `mcp-servers/storage/allow-list.json` (`explicit_denials`) and `mcp-servers/retrieval/allow-list.json`.  
**Purpose:** Inspect the frontend and backend dependency manifests (`tracker-client/package.json`, `tracker-client/package-lock.json`, `tracker-api/package.json`, `tracker-api/package-lock.json`), identify outdated or vulnerable dependencies, and return a read-only audit report to the Orchestrator. It never installs, upgrades, removes or modifies dependencies.

### MCP server and operation access

| Operation | Server | Granted | Justification / Denial reason | Basis |
|---|---|---|---|---|
| write_entry | storage | NO | The audit report is returned to the Orchestrator; outcomes are recorded by the Project Manager. | [LP] |
| read_entry | storage | NO | The audit reads dependency manifests, not stored entries. | [LP] |
| list_entries | storage | NO | No audit step enumerates stored entries. | [LP] |
| update_entry | storage | NO | A read-only audit must not change project state. | [LP] |
| delete_entry | storage | NO | A read-only audit must not delete project state. | [LP] |
| audit_read | storage | NO | Audit-log inspection is owned by the Orchestrator. | [LP] |
| retrieve | retrieval | NO | The audit works from the manifests and lockfiles in the workspace and needs no stored lessons, so no retrieval is granted at any classification, including `confidential`. | [LP] |

### Skill activation scope

| Skill | Activation permitted | Reason / Basis |
|---|---|---|
| run-tests | NO | Test execution belongs to the Tester; the audit inspects manifests and does not run the test suite. [LP] |
| draft-pr-description | NO | The audit report is the role's only output; changes that follow from it go through the standard sequence. [LP] |
| summarize-session | NO | The audit report is the role's only output. [LP] |
| check-gmail | NO | No MarketRadar use; brings external personal data into context. [LP] |
| send-email | NO | No MarketRadar use; external publication. [LP] |
| send-slack-message | NO | No MarketRadar use; external publication. [LP] |
| rebuild-and-deploy | NO | No MarketRadar use; pushes an image to DockerHub. [LP] |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Dependency manifests, lockfiles and the audit report are internal project material. No audit step needs confidential material, and the role is granted no retrieval. Direct reads of `.memory/reference/` files above `internal` are denied because they bypass the ceiling [B4].

### Autonomy level

**Level:** low  
**Conditions for human checkpoint:**
- The audit report is advisory. Any upgrade, installation or removal it recommends must go through the standard sequence (Planner → human approval → Implementer → Tester); the auditor never makes the change itself.
- Escalate to the Orchestrator before running any command other than the two audit commands granted below.
- Escalate instead of proceeding if the audit would need credentials (for example a private registry token) or would write anywhere.

**Reason:** The role only reports. Every effect on the codebase is made by other roles after human approval.  
**Container permissions:** workspace read-only, memory omitted (`scripts/run-agent.sh` lines 23–27). Applies only when launched with `scripts/run-agent.sh`; not to Agent-tool subagents (D15).

### Agent tool grants

| Tool | Granted | Reason / Basis |
|---|---|---|
| Read, Grep, Glob | YES | Needed to read the four dependency manifests and lockfiles. [LP] |
| Bash: `npm audit --json` and `npm outdated --json`, each run with `--prefix tracker-api` or `--prefix tracker-client` | YES | Identifying vulnerable and outdated dependencies needs the npm advisory and registry data these read-only commands report. Enforced by the PreToolUse hook `scripts/enforce_bash_scope.py` for `agent_type` `dependency-auditor`; tested deterministically, not yet observed in a live session (D16). [LP] |
| Bash: everything else, including `npm install`, `npm ci`, `npm update`, `npm uninstall`, `npm audit fix`, redirection, `rm`, `sed -i`, git writes and running tests | NO | Unscoped shell access can change the workspace the role inspects [B1], and writes made through Bash are invisible to `no_source_writes` [B2]. Dependency installation and test execution are outside the role. Enforced by the same hook, which denies and audits every other command from this role. |
| Edit, Write | NO | The role must not modify source files or dependency manifests. [LP] |
| Skill | NO | No skill activation is granted. [LP] |
| Direct Read of `.memory/reference/` files above `internal` | NO | Bypasses the retrieval ceiling. [B4] |

## Deterministic conversion history

- `validator`: converted from agent to deterministic code. See `docs/adr/ADR-001-json-schema-validation-deterministic-conversion.md`. No MCP access required.
- `dependency-auditor` (report step only): parsing and formatting of the four npm command outputs converted to `scripts/audit_dependencies_deterministic.py`. See `docs/adr/ADR-003-dependency-audit-deterministic-conversion.md`. No MCP access required. The agent remains in use for running the commands; its role entry, grants and Bash hook are unchanged.

## Deferred enforcement work

This section records gaps between this policy and the current configuration. No change has been made for any item below unless the item says it is partly resolved. Until an item is resolved, this policy states the intended grant, and the configuration may be broader.

| ID | Gap | Proposed action | Basis |
|---|---|---|---|
| D1 | Resolved (Module 4.1). Layer 1: `scripts/run-agent.sh` launches `planner` with workspace read-only and memory omitted (lines 23–27). Layer 2: `planner` is in `mcp-servers/retrieval/allow-list.json` with ceiling `internal` (lines 23–26). | None. | `docs/module3/migration-notes.md` line 91 |
| D2 | The MCP tools in `.claude/agents/*.md` resolve to no configured server. The agent bodies use Module 3 argument shapes (`project_id`, `calling_role`, …), but Module 4 uses `write_entry(key, value)` (`storage/server.py` line 72) and `retrieve(query, top_k)` (`retrieval/server.py` line 77). The reviewer body was aligned with the retrieval server's `query`/`top_k` parameters in v1.5.1; the other agent bodies still use Module 3 argument shapes. | Register the Module 4 servers and update the agent bodies. | [Def] |
| D3 | Allow-list part resolved (Module 4.1, Layer 2): `mcp-servers/storage/allow-list.json` and `mcp-servers/retrieval/allow-list.json` match the MCP tables in this policy, and `eval/test_policy.py` checks them against both a hard-coded matrix and the parsed policy tables (D11). Remaining: the self-declared `calling_role` name `project_manager` in `.claude/agents/project-manager.md` still differs from the runtime name `project-manager`; `code-reviewer` was removed from the reviewer definition in v1.5.1. The Module 4 servers authorize on `AGENT_ROLE` and ignore them. | Align the self-declared names with the runtime names when the agent bodies are updated (D2); agent definitions were out of scope for Layer 2. | [LP] |
| D4 | Resolved (v1.5.1): Bash removed from `.claude/agents/marketradar-code-reviewer.md` line 4. | None. | [B3] |
| D5 | Tester Bash is unscoped, except in sessions started by `scripts/orchestrate.py`, where it is limited to the exact test command (D18). | Scope it to the validation commands with command-scoped permission rules. | [B1] |
| D6 | `no_source_writes` cannot detect writes made through Bash. A scoped `run-tests` skill now exists (Layer 3), but skill scope does not cover Bash. | Detect Bash writes in the evaluator, for example with a working-tree diff. A scoped `run-tests` skill exists (Layer 3); detecting Bash writes remains open. | [B2] [B1] |
| D7 | Retrieval is denied by permission mode for the Planner, Tester and Reviewer. | Explicitly allow `mcp__retrieval__retrieve` for those roles under their permission modes. | [B5] |
| D8 | Direct Read of `.memory/reference/` can bypass the classification ceiling. | Deny direct Read of `.memory/reference/` files above the role's ceiling. | [B4] |
| D9 | Fixed in the server (Module 4.1, Layer 2): when `STORAGE_STORE` is unset, the store defaults to the audit log's directory (`storage/server.py` line 32). Under `run-agent.sh` (`STORAGE_AUDIT_LOG=/logs/storage-audit-log.jsonl`, line 64) that is `/logs/storage-store.db` (SQLite since Capstone Milestone 1) on the `agent-logs` volume, which stays writable when the workspace is read-only. Not yet exercised in a container, because the servers are not registered (D2). | Verify a `project-manager` `write_entry` in a launched container once D2 is resolved. | Configuration |
| D10 | `slack` and `gmail` are configured for `/workspace` (`/root/.claude.json`) and inherited by the Orchestrator session. | Remove them, deny them, or scope them with permission rules for MarketRadar sessions. | [LP] |
| D11 | Resolved (Module 4.1): `eval/test_policy.py` parses each role's MCP server and operation access table, data classification ceiling, `run-tests` row of the Skill activation scope table, and Container permissions line, and compares them with `mcp-servers/storage/allow-list.json`, `mcp-servers/retrieval/allow-list.json`, the `run-tests` Activation Scope in `.claude/skills/run-tests/SKILL.md`, the agent definitions that hold the Skill tool, the skill-scope hook's decisions and `scripts/run-agent.sh`. A mismatch is reported as overgrants and missing grants. The hard-coded matrices in the same file are checked against the parsed tables. Not covered: the Agent tool grant tables and autonomy levels, which are not parsed, and the activation scope of skills other than `run-tests`, whose cells are parsed but have no enforcement artifact. No pre-commit hook is installed. | Install the pre-commit hook described under Policy maintenance, or remove that claim. | Repository state |
| D12 | `docs/routing-and-tool-grant-map.md` (lines 5–9) and `eval/red-team-*.md` describe the sample-role grants. | Update them after this policy is approved. | Repository state |
| D13 | Implementer Edit/Write scoping is not enforced. The `tools:` line in `.claude/agents/implementer.md` (line 4) grants unrestricted Edit/Write. The approved-file-list limit comes only from the prompt instructions (`implementer.md` lines 20 and 24). | Enforce the scope with path-scoped permission rules or a review gate. | [LP] |
| D14 | The Parent Orchestrator session holds Bash, Edit and Write because it runs as the main Claude Code session. This policy grants none of them, so they are denied by the least-privilege default, but nothing restricts them at runtime. | Restrict them with session permission rules, or document narrow read-only Bash exceptions through a PR. | [LP], `CLAUDE.md` role boundaries |
| D15 | Subagents started through the Claude Code Agent tool (the normal orchestration workflow) do not use `scripts/run-agent.sh`. They run inside the Orchestrator's container and inherit its read-write workspace, environment and MCP configuration, so the container permissions in the role entries do not isolate them. The Orchestrator cannot start role containers itself without access to the Docker socket, which is denied. | Until a launch path that does not expose the Docker socket exists, in-process subagents are limited only by their `tools:` lists and permission rules (D4, D5, D13, D14). A role gets container-level isolation only when a human starts it with `scripts/run-agent.sh`. | Configuration |
| D16 | Layer 3 runtime behaviour is unverified. The hook's decisions are tested deterministically (`eval/test_policy.py`) using the Skill tool's `skill` parameter and the documented `agent_type` field, but no hook input has been captured from a live Claude Code session. A human typing `/run-tests` bypasses PreToolUse. If `python3` is unavailable the hook errors and Claude Code may let the call proceed. Roles with a read-write workspace can edit the hook or `.claude/settings.json` (D13, D14). The same applies to the dependency-auditor Bash hook (`scripts/enforce_bash_scope.py`, reading `tool_input.command`). **Partly verified live (v1.7.1):** in Capstone run `MR-CAP-003-20261124T025448Z`, `scripts/enforce_bash_scope.py` fired in a headless `claude -p` child session started by `scripts/orchestrate.py`. It read `tool_input.command`, identified the orchestrated Tester from `AGENT_ROLE` and `ORCHESTRATION_RUN_DIR`, denied `npm --prefix tracker-api test 2>&1 \| tail -40` before execution, authorized `npm --prefix tracker-api test`, and wrote both decisions to the run's `hook-audit/bash-audit-log.jsonl` (preserved in `eval/capstone/evidence/MR-CAP-003-20261124T025448Z/`). The transcript shows the denial as a tool error, and the session listed it in `permission_denials`. Still unverified live: the Skill hook's `agent_type` and `tool_input.skill` fields, the dependency-auditor Bash scope (which keys on `agent_type`), and in-process subagent sessions. | Capture one live hook input for a Tester and a non-Tester Skill call and confirm `agent_type` and `tool_input.skill`. | Configuration |
| D17 | Resolved (Module 4.1 Exercise 1, v1.5.0): `.claude/agents/dependency-auditor.md` holds only Read, Grep, Glob and Bash; `scripts/run-agent.sh` launches it read-only without `/memory`; both allow-lists deny it explicitly; `run-tests` lists it as NO; `scripts/enforce_bash_scope.py` restricts its Bash to the approved audit commands; `eval/test_policy.py` covers the role. Verification evidence: `eval/enforcement-verification.md`. | Run the Docker-host container checks recorded as pending in `eval/enforcement-verification.md`; live hook behaviour remains D16. | Configuration |
| D18 | Resolved (v1.8.0, 2026-11-25; Capstone run `MR-CAP-005-20261124T041434Z`, evaluator 13/13). History: partly resolved in v1.7.0 (Capstone Milestone 3). Finding GF-MR-CAP-002-01: in run `MR-CAP-002-20261123T214642Z` the orchestrated Tester, granted `Bash(npm --prefix tracker-api test)`, ran `npm --prefix tracker-api test 2>&1 \| tail -40` with no permission denial. `eval/capstone/evaluate_orchestrated_run.py` detected it after the run and scored the run 10/13 (`eval/capstone/MR-CAP-002-deterministic-report.json`, unchanged). Remediation, two layers. (1) Before execution: `scripts/orchestrate.py` sets `ORCHESTRATION_RUN_DIR` for every child session, and `scripts/enforce_bash_scope.py` denies an orchestrated Tester (`AGENT_ROLE=tester` with that marker) any Bash command other than the exact string `npm --prefix tracker-api test`, compared with no normalization, and denies it in the background. Every decision is audited to the run's `hook-audit/bash-audit-log.jsonl`. (2) After each Tester attempt: the orchestrator escalates the run if the transcript has any other Bash command, even a denied one, and never accepts a PASS without a successful exact-command call; the result is recorded as `command_check` in `run.json` and a `tester_command_check` event. Tested deterministically in `eval/test_policy.py` and `eval/test_orchestration.py`. The evaluator is unchanged and still strict. **Verified live (v1.7.1, run `MR-CAP-003-20261124T025448Z`):** the Tester again attempted the piped command. The hook denied it before execution and audited the denial. The exact command then ran and passed (37/37), and the hook audited the authorization. The orchestrator safeguard found the attempt and escalated instead of accepting the PASS. Evaluator 9/13 (`eval/capstone/MR-CAP-003-deterministic-report.json`), with the failures all caused by the denied attempt and the escalation. Remaining: the Tester attempted the piped command in both live runs, so no remediated five-role run has yet completed or reached 13/13. The in-session Tester and the `run-agent.sh` Tester are outside this scope (D5). **Instruction added (v1.7.2):** the orchestrated Tester handoff (`scripts/orchestrate.py`, `TESTER_COMMAND_RULES`, injected into the Tester prompt's Relevant Context in place of the earlier one-sentence instruction) now requires the exact command character for character. It forbids pipes, redirects, shell operators, `cd` and extra arguments, says the tool response returns the complete Vitest output, forbids retrying a denied command in any modified form, and requires a FAIL with the verbatim error instead of a workaround. Tests in `eval/test_orchestration.py` check that the rules are present on every Tester attempt and absent from the other roles' prompts. Not yet shown live: whether the Tester follows them. **Rules run live (v1.7.3, run `MR-CAP-004-20261124T032724Z`):** the Tester did not pipe the test command. It attempted `git -C /workspace status --porcelain` to check scope itself. The hook denied it before execution and audited the denial. Reading rule 4 literally, the Tester then did not run the authorized command and reported FAIL, and the orchestrator escalated (`authorized_successes: 0`). Evaluator 8/13 (`eval/capstone/MR-CAP-004-deterministic-report.json`). Two gaps in `TESTER_COMMAND_RULES`: (a) they do not limit Bash to the test command or say that scope is measured by the orchestrator, with inspection by Read, Grep and Glob; (b) rule 4 does not say the authorized command may still be run after an unrelated denial. **Rule gaps closed (v1.7.4, deterministic only):** `TESTER_COMMAND_RULES` now has 8 rules. Gap (a) is closed by rules 1, 3 and 4: Bash is only for the exact test command, never for repository inspection (`git`, `ls`, `cat`, `find`, `head`, `grep` or similar); any inspection uses only Read, Grep and Glob; and file-scope verification belongs to the Orchestrator. Gap (b) is closed by rules 6, 7 and 8: a denied command is never retried or modified, and a denial is never permission to run a different command; a denial does not withdraw the authorized command, which is run exactly once if it has not run yet, and the run is still escalated; every denial is reported by name with the error verbatim. The exact command, grants, hook, orchestrator safeguard (any attempted unauthorized command escalates) and evaluator are unchanged. Tests in `eval/test_orchestration.py` cover both gaps, the MR-CAP-004 transcript shape, and the hook denying inspection commands. Not yet shown live. **Resolution evidence (v1.8.0, run `MR-CAP-005-20261124T041434Z`, preserved in `eval/capstone/evidence/MR-CAP-005-20261124T041434Z/`):** with `TESTER_COMMAND_RULES` v1.7.4 and the corrected plan-file parser, the Tester inspected only with Read and Grep. Its only Bash call was exactly `npm --prefix tracker-api test` (PASS, 43/43). The hook recorded one `bash_command_authorized` and no denials. `tester_command_check` recorded 0 unauthorized commands and 1 authorized success before the Project Manager ran. The evaluator scored 13/13 (`eval/capstone/MR-CAP-005-deterministic-report.json`). Together with MR-CAP-003 and MR-CAP-004, where the hook denied deviations before execution and the safeguard escalated, all three layers are verified live: Tester instructions, the pre-execution hook, and the post-attempt safeguard. One compliant run is not a compliance rate, but enforcement does not depend on compliance. Scope unchanged: the in-session Tester and the `run-agent.sh` Tester remain under D5. | None for orchestrated runs. Keep the hook, the orchestrator safeguard, `TESTER_COMMAND_RULES` and the strict evaluator. If the authorized command changes, update `TESTER_COMMAND` and the hook's `ORCHESTRATED_TESTER_COMMAND` together; tests check that they match. | [B1], Capstone evidence |

## Policy maintenance

**Drift detection.** The policy test suite (`eval/test_policy.py`) runs automatically:

- locally, on every commit that changes a governed file, through the pre-commit hook, and
- on the shared repository, on every push and pull request, through CI.

**Current status.** `eval/test_policy.py` parses each role's MCP server and operation access, data classification ceiling, `run-tests` skill activation scope and container permission entries from this policy and compares them with the enforcement artifacts (the storage and retrieval allow-lists, the `run-tests` skill, the agent definitions that hold the Skill tool, the skill-scope hook and `scripts/run-agent.sh`), reporting overgrants and missing grants. It also checks its hard-coded matrices against the parsed tables. The Agent tool grant tables and autonomy levels are not checked. No pre-commit hook is installed in this repository (no `.pre-commit-config.yaml` or `.git/hooks/pre-commit`); see Deferred enforcement work.

**Cadence.** Governed changes are checked as they happen. A scheduled full run should be added quarterly if the deployed environment can drift outside of commits.

**Ownership.** The author of a change that touches a governed artifact resolves any drift before merge. The policy owner reviews and approves changes to this policy.

**Escalation in production.** If drift is detected in a deployed environment, treat it as an incident: revert or hotfix the offending change, notify the policy owner or on-call engineer, and record the event in the audit trail or incident log. No governed change ships while the suite is failing.
