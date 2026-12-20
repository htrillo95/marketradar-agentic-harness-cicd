# MarketRadar Capstone: Operations Runbook

**Scope:** operating the governed change pipeline (Planner → human approval → Implementer → Code Reviewer → Tester → Project Manager) through `scripts/run-orchestration.sh` on a Docker host.

**Monitoring model:** monitoring is **manual and per run**. There is no continuous monitoring, alerting, dashboard or scheduler. An operator starts each run, reads its status and evidence, and decides what happens next. The pipeline never commits, pushes or merges.

**Evidence labels:**
- **[Live]:** demonstrated in a preserved run.
- **[Tested]:** covered only by automated tests with a fake Claude binary.
- **[Unverified]:** documented or read from the code, with no live run or test.

## 1. Prerequisites and pre-run verification

**Host requirements:**
- Docker (Docker Desktop on macOS, or Linux), Git and bash.
- A normal clone, not a worktree or submodule; the launcher refuses those.
- The launcher refuses to run inside a container.

**Runs directory:** the launcher stores runs on the host in `$MARKETRADAR_RUNS_DIR`, or `~/.marketradar/orchestration-runs` if that variable is unset. The host commands below use this shell variable:
```bash
RUNS="${MARKETRADAR_RUNS_DIR:-$HOME/.marketradar/orchestration-runs}"
```
Inside the run container the same directory is always `/root/.marketradar/orchestration-runs`. That container path is what `--run-dir` takes.

**Before the first run, and after any image or dependency change:**
```bash
docker build -t agentic_engineer_4 .
docker run --rm -v "$PWD":/workspace -w /workspace agentic_engineer_4 npm --prefix tracker-api ci
scripts/run-orchestration.sh verify </dev/null
```

**Expected `verify` result:** JSON with `"passed": true` and all 17 required checks passing. **[Live]** on 2026-11-28 and 2026-12-05.
- On Docker Desktop, the informational `tests_cannot_write_workspace` fails; this is expected (E-4).
- If any required check fails, `verify` exits 1. **Do not start runs until it passes.**

**Before each run:**
- **Start from a working tree whose state you know.** Preferably commit or stash your own changes first. The rollback baseline captures every tracked and untracked, non-ignored file as it stands when the run starts.
- **Write a new task file** with `task_id`, `goal` and `acceptance_criteria`. `task_id` may contain only letters, digits, `.`, `_` and `-`. Don't reuse the committed fixtures `orchestration-task-MR-CAP-001.json` to `MR-CAP-006.json`, which describe changes that already exist.
- **One run at a time per checkout.** Concurrent runs against the same checkout aren't supported: file-scope checks compare snapshots of the shared workspace.

## 2. Credentials and operational boundaries

**Credentials:**
- `plan` and `run` need **exactly one** of `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`, exported in the current shell only. The launcher refuses zero or two.
- `approve`, `status` and `verify` receive **no** credential.
- Credentials are passed into the container as environment variables only. Never write a credential into a file in the repository, a task file or project memory.
- For authentication failures (HTTP 401, "Not logged in"), see §9.

**Boundaries enforced for every run:**

| Boundary | Enforcement | Evidence |
|---|---|---|
| Dedicated, short-lived container per command | `docker run --rm`; no Docker socket inside | [Live] |
| `.git`, `.memory/knowledge`, `.memory/reference` | Mounted read-only | [Live] (`git_dir_read_only`) |
| Agent-written tests | Run as uid 65534, with no credentials, no DNS and no external network; loopback allowed | [Live] (MR-CAP-006, CAP-HO-01) |
| Tester commands | Only `npm --prefix tracker-api test`; anything else is denied before it runs, and the run escalates | [Live] (MR-CAP-003, MR-CAP-004) |
| Cost | $0.60 per agent session and $2.00 per run (defaults). Set at `plan`, recorded in `run.json` `limits` and bound to the approval. | Configured; budget stop [Tested] only |
| Step time | 900 s per session (`step_timeout_seconds`). Recorded in `limits` and bound to the approval. | Configured; [Unverified] (no test or live case) |
| Attempts | `--max-attempts`, default 2, shared by review REJECT and Tester FAIL. Set at `run`, after the approval check, and recorded as `limits.max_attempts`. **Not** part of the approval. | [Live] (C7-DRILL-01) |

**Known limits:**
- Claude processes keep general internet access.
- On Docker Desktop the contained test user can write the mounted workspace (E-4).
- The Implementer's edits aren't restricted by path in advance. Scope is checked after each session.

## 3. Starting, approving and running

Run these on the host from the repository root. `--run-dir` takes the container path, `/root/.marketradar/orchestration-runs/<run-id>`. On the host the same directory is `"$RUNS/<run-id>"`.

1. **Plan** (Planner only):
   ```bash
   scripts/run-orchestration.sh plan --task eval/fixtures/<task>.json --review
   ```
   - It prints the run directory and stops at `awaiting_approval`.
   - `--review` is required for capstone acceptance runs (AC-14).
   - Optional: `--step-budget-usd` and `--run-budget-usd`.
2. **Read the plan** on the host before approving:
   ```bash
   cat "$RUNS/<run-id>/plan.md"
   ```
   Check the file list in particular: it becomes the approved scope.
3. **Approve.** This must be done by a person, never an agent:
   ```bash
   scripts/run-orchestration.sh approve --run-dir /root/.marketradar/orchestration-runs/<run-id> --approved-by "<your name>"
   ```
   It refuses if the run isn't `awaiting_approval`, or if `plan.md` changed after planning. The approval is bound to the plan's SHA-256, the file list, the review flag, and the cost and step-time limits.
4. **Run** the remaining roles:
   ```bash
   scripts/run-orchestration.sh run --run-dir /root/.marketradar/orchestration-runs/<run-id> [--max-attempts N]
   ```
   - `run` refuses (`implementation_refused`) if there's no approval, or if the plan, file list, review flag or limits changed after approval. **[Tested]**
   - `--max-attempts` (default 2) is chosen here, not at approval.
   - Exit code 0 means `complete`; 1 means `escalated` or `failed`.

## 4. Monitoring a run

**Status:**
```bash
scripts/run-orchestration.sh status --run-dir /root/.marketradar/orchestration-runs/<run-id>
```
This prints `run.json`. You can also read `"$RUNS/<run-id>/run.json"` directly on the host.

| `status` | Meaning | Operator action |
|---|---|---|
| `planning` | Planner running | Wait |
| `awaiting_approval` | Plan ready | Review `plan.md`, then approve, or abandon the run |
| `approved` | Approved, not yet run | Start `run` |
| `running` | Implementation in progress | Wait. If the process has stopped and the status is still `running`, see §7.3. |
| `complete` | Tester PASS with the exact command; outcome recorded and read back | Evaluate (§5), then review the diff and commit it yourself |
| `escalated` | A control stopped the run | §6 |
| `failed` | A role session didn't complete | §6 |

**Key fields:**
- `status_reason`;
- `limits`;
- `executions[]`: per session, `status`, `exit_code`, `total_cost_usd`, `budget_usd`, `budget_exceeded`, `files_changed`, `permission_denials`;
- `approval`, `outcome_record`;
- `rollback_baseline`, and `rollback` when a rollback happened.

**Event log:** `"$RUNS/<run-id>/events.jsonl"`. The orchestrator writes these events:
- `run_created`, `plan_approved`, `implementation_refused`;
- `role_started`, `role_finished`;
- `review_result`, `test_result`;
- `tester_command_check`, `test_containment_check`;
- `routed_to_implementer`, `budget_exhausted`, `rollback`;
- a final `run_<status>` (for example `run_complete`, `run_escalated`).

**Audit logs** under `"$RUNS/<run-id>/"`:
- `mcp-audit/storage-audit-log.jsonl` and `mcp-audit/retrieval-audit-log.jsonl`;
- `hook-audit/bash-audit-log.jsonl` and `hook-audit/test-containment-log.jsonl`;
- one `<NN>-<role>.jsonl` transcript per session, with its `.prompt.md` and `.stderr.txt`.

## 5. Evaluating a finished run

```bash
docker run --rm --entrypoint python3 -v "$PWD:/workspace" -v "$RUNS:/runs:ro" \
  -w /workspace agentic_engineer_4 eval/capstone/evaluate_orchestrated_run.py /runs/<run-id>
```
- **What it checks:** 13 deterministic checks: transcripts, routing order, approval before implementation, file scope, tool authorization, permission denials, Tester command evidence and consistency, retry routing, review gate, outcome record, MCP audit consistency, completion.
- **Acceptance:** a run counts only at **13/13** (AC-06).
- **Costs:** the report's `metrics.totals` gives total cost, tokens, agent time and tool calls.
- **Optional quality scoring** (paid, one judgment): `eval/capstone/score_run_rubric.py`. It scores only acceptance runs that pass 13/13, and model scores need human review (AC-07).

## 6. Escalation conditions and operator actions

The orchestrator decides escalation deterministically. Every terminal `escalated` or `failed` run that changed files is rolled back automatically (§7).

| Condition (`status_reason`) | Status | Evidence | Operator action |
|---|---|---|---|
| Tester ran or attempted an unauthorized command | `escalated` | [Live] | Read `hook-audit/bash-audit-log.jsonl` and the Tester transcript. Treat it as a governance finding; don't re-run unchanged. |
| Tests still failing after `--max-attempts` attempts | `escalated` | [Live] | Read the `test_result` events and the Tester report. Fix the task or plan, then start a new run. |
| Review REJECT repeated up to the attempt limit | `escalated` | [Tested] | Read the `review_result` events and the Reviewer findings. |
| Implementer changed files outside the approved list | `escalated` | [Tested] | Compare `files_changed` with `approval.approved_files`. Check the rollback. |
| Planner, Reviewer or Tester changed files; Planner listed no files | `escalated` | [Tested] | Read the transcript for that role. |
| Tester PASS without a successful exact command; containment refused | `escalated` | [Tested] | Check `tester_command_check` and `test_containment_check`. Re-run `verify`. |
| Session stopped by its cost budget, or run budget exhausted (`budget_exhausted`) | `escalated` | [Tested] | Compare `total_cost_usd` with `limits`. Re-plan with a smaller task, or deliberately set budgets on a new `plan`. |
| Rollback baseline couldn't be captured | `escalated` | [Tested] | Nothing was changed. Check the runs directory's location and permissions. |
| A role session didn't complete (non-zero exit, error or timeout) | `failed` | [Tested], except timeout [Unverified] | Read that session's `.stderr.txt`. Check credentials (§9) and network. |

For every escalation:
1. Read `status_reason`.
2. Check the `rollback` result (§7).
3. Record what happened.
4. Never edit the run directory's evidence.

## 7. Rollback

### 7.1 How it works

- **Baseline:** after approval, and before the first Implementer session, `run` copies every tracked and untracked, non-ignored file into `<runs root>/.rollback/<run-id>`. That is outside the repository and the run directory.
- **When it happens:** when a run ends `escalated` or `failed` after changing files, each path the run changed is restored, re-created or deleted to match the baseline.
- **Conflicts:** a path is restored only if it still holds what the session left. If it was edited since, it's left alone and recorded as a `conflict`.
- **Post-run copies:** saved under `<store>/after/` before anything is restored.
- **Not rolled back:**
  - retries (REJECT or FAIL) and completed runs;
  - `.git`, git-ignored files and paths outside the repository;
  - nothing is ever done with git commands.

**Evidence:**
- **[Live]** after a test-failure escalation (C7-DRILL-01): `outcome: complete`, `verified: true`, one file restored.
- **[Tested]** after a scope escalation, a failed session, a budget stop, conflicts and a rollback error.

### 7.2 Verifying a rollback

Read the `rollback` object in `run.json`, or the `rollback` event in `events.jsonl`:

| Field | Values |
|---|---|
| `outcome` | `complete` (no problems, all verified); `partial` (some paths restored, some not); `failed` (nothing restored) |
| `verified` | `true` when every restored path matches its baseline |
| `paths[].action` | `restored`, `recreated`, `deleted`, `conflict`, `error`; with `detail` |
| `store` | Container path of the rollback store |

Then confirm on the host with `git status` and `git diff`, comparing against the state you started from.

**Rollback store retention:**
- The store is **kept** after any rollback, with `rollback_baseline.retention_reason: "recovery data for the rollback; remove manually"`.
- It's removed automatically after a completed run, and after an escalated or failed run that changed no files.
- On the host it's at `"$RUNS/.rollback/<run-id>"`. The `store` value in `run.json` is the container path, `/root/.marketradar/orchestration-runs/.rollback/<run-id>`.
- Delete it yourself only once the recovery is settled.

### 7.3 Incomplete or unsuccessful rollback

**Manual recovery rules** (apply to every case below):
- **Preserve before restoring.** A `conflict` path, or any file changed after the run, may hold your own edits. Copy its current content somewhere outside the repository, or commit or stash it, before you replace it.
- **Restore path by path,** only for the paths the run changed (`rollback.paths`, `executions[].files_changed`). Don't reset or clean the whole working tree, and don't overwrite files you haven't inspected.
- **Check the result** with `git status` and `git diff`.

| Situation | What it means | Action | Evidence |
|---|---|---|---|
| `outcome: partial` or `failed`, or `verified: false` | Some paths weren't restored | For each `conflict` or `error` path, read `detail`. Baseline copies are in `"$RUNS/.rollback/<run-id>"`: `index.json` maps paths to SHA-256, the content is in `blobs/<sha256>`, and the run's last version is in `after/<path>`. Following the rules above, restore each path from its baseline copy. | [Tested] |
| Rollback raised an error | The terminal status is still recorded; `rollback.error` is set | As above. Keep the store. | [Tested] |
| Status still `running` after the process stopped (container killed, host restart) | `_finish()` never ran, so **no automatic rollback happened** | Treat the workspace as modified. Check `git status` and `git diff` against the approved files, using `executions[].files_changed` where recorded. Following the rules above, restore from the store's baseline copies or from Git. The store wasn't cleaned up. | [Unverified]: from the code, no test or live case |

## 8. Safe recovery and resuming

- **A finished run can't be resumed.** After `escalated` or `failed`, `run` refuses, because no approval is valid, and `approve` refuses because the run isn't `awaiting_approval`. Recovery always means **a new plan and a new approval**.
- **Before starting a new run, confirm all of these:**
  1. the workspace is back to a known state: rollback `complete` and `verified: true`, or resolved by hand and checked with `git status` and `git diff`;
  2. the cause in `status_reason` is understood and addressed, in the task, the plan or the environment;
  3. `scripts/run-orchestration.sh verify </dev/null` passes, if the environment or image changed;
  4. no other run is active on this checkout.
- **Changing limits:**
  - Cost budgets are set on the new `plan` (`--step-budget-usd`, `--run-budget-usd`) and can't change after approval.
  - The attempt limit is set when you start `run` (`--max-attempts`) and isn't part of the approval.
- **After a `complete` run:** review the diff and the evaluator result, then commit through the normal pull request process, where CI's required checks apply.

## 9. Common incidents

| Symptom | Cause and fix |
|---|---|
| `run-orchestration.sh runs on the Docker host, not inside a container.` | Run it in a host terminal |
| `iptables is not installed; rebuild the image` | Rebuild the image from this repository (§1); the DockerHub course image may not include it |
| `could not install the IPv4 rules (is the container started with --cap-add NET_ADMIN?)` | Start containers only through the launcher |
| `… .git is not a directory …` | Use a normal clone |
| `Set exactly one of CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY in this shell.` | Export one credential, not both |
| HTTP 401, or "Not logged in · Please run /login" | The credential was rejected: it may be expired, revoked or invalid, or badly formatted (truncated, or with a line break or extra characters from copying). Check that the intended variable is the only one exported. Then replace the credential: for an OAuth token, create a new one with `claude setup-token`; for an API key, use a current key from your account. Export it on one line. `claude auth status` doesn't validate a token. |
| `vitest: not found`, or tests fail to start | Run `npm --prefix tracker-api ci` in the image (§1) |
| First `verify` or run is slow | The embedding model (about 90 MB) is downloading into `.cache/` |
| A pasted command sequence stops after `verify` | Suspected, not confirmed: `docker run -i` reads later commands from stdin. Use `</dev/null` or run commands from a script. |
| `refused: plan changed after approval` (or a changed file list, review flag or limits) | Don't edit a run directory after approval. Start a new plan. |

## 10. References

| Topic | Source |
|---|---|
| Launcher: host-only, worktree refusal, credentials, mounts, runs directory, `verify` | `scripts/run-orchestration.sh` |
| Commands, statuses, approval binding, escalation, budgets, timeout, events | `scripts/orchestrate.py`: `main()`, `cmd_plan()`, `cmd_approve()`, `check_approval()`, `cmd_run()`, `_incomplete()`, `_finish()`, `run_limits()` |
| Rollback, conflicts, store retention | `scripts/orchestrate.py`: `capture_baseline()`, `rollback_run()`, `_apply_store_retention()`, `_rollback_on_finish()` |
| Boundary checks | `scripts/verify_execution_boundary.py`, `scripts/orchestration-entrypoint.sh`; `docs/capstone/execution-boundary-verification.md` |
| Post-run evaluation | `eval/capstone/evaluate_orchestrated_run.py`; `eval/capstone/score_run_rubric.py` |
| Automated tests (approval refusals, escalations, budgets, rollback) | `eval/test_orchestration.py` |
| Specification, statuses, acceptance criteria, gaps | `docs/capstone/workflow-spec.md` §2.6, §2.7, AC-06, AC-07, AC-09, AC-11, AC-14, E-1 to E-4, G9 |
| Governance and policy | `docs/governance-policy.md`; ADR-008, ADR-009 |
| Setup, concurrency, troubleshooting | `README.md`: "Capstone Quickstart", "Parallel sessions", "Troubleshooting" |
| Live evidence: completed runs | `eval/capstone/evidence/MR-CAP-006-20261128T204608Z/`, `CAP-HO-01-20261130T022750Z/` |
| Live evidence: Tester command escalation | `eval/capstone/evidence/MR-CAP-003-*`, `MR-CAP-004-*` |
| Live evidence: retry, attempt-limit escalation, rollback | `eval/capstone/evidence/C7-DRILL-01-20261203T031207Z/`; `eval/capstone/evidence/C7-DRILL-01-20261203T031207Z.md` |
| Fresh-clone verification | `docs/capstone/host-evidence/fresh-clone/` |
