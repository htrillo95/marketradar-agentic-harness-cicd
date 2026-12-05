# Execution Boundary Verification: 2026-11-28

Host-side checks of the capstone run container (governance v1.9.0 to v1.9.2; workflow spec E-1 to E-4 and E-6).

This record covers two host checks run on the same day:
- **Check 1:** the original 14 required checks.
- **Check 2 (E-6 preparation):** all 17 required checks, adding `git_dir_read_only`, `git_snapshot_after_contained_tests` and `retrieval_vector_mode`. See "Check 2" below.

The sections up to "Earlier attempt" describe check 1.

## Provenance

- **Who ran it:** the repository owner, on their Docker host.
- **How it was recorded:** transcribed from the owner's report of the output. **The raw JSON output is not stored in this repository.**
- **Code checked:** the working tree on branch `capstone/milestone-3-evidence` at the time, HEAD `7e1e402` plus the execution-controls changes. Those changes were committed afterwards, unchanged, as `109bee9` ("capstone: add execution boundary, test containment and budget controls").
- **Later additions:** `git_dir_read_only`, `git_snapshot_after_contained_tests` and `retrieval_vector_mode` were added to `scripts/verify_execution_boundary.py` after `109bee9`, in E-6 preparation. They ran in check 2.
- **What it is:** a boundary check. It made no model call and started no orchestration.

## Command

From the repository root on the host:

```bash
docker build -t agentic_engineer_4 . && scripts/run-orchestration.sh verify
```

`verify` starts a run container with the same options as `plan` and `run` (`scripts/run-orchestration.sh`), including `--cap-add NET_ADMIN`, no-new-privileges and the entrypoint `scripts/orchestration-entrypoint.sh`. It runs `scripts/verify_execution_boundary.py` inside that container after the entrypoint has installed the firewall rules and dropped CAP_NET_ADMIN. No credential is passed for `verify`.

## Environment

- **Host:** macOS with Docker Desktop (exact versions not recorded).
- **Workspace mount:** the repository is bind-mounted through Docker Desktop file sharing.
- **Image:** `agentic_engineer_4`, rebuilt from the working tree's `Dockerfile`, which installs `iptables`.

## Result

**Overall `"passed": true`.**
- The script returns `passed: true` only when no required check fails.
- It defines 14 required and 4 informational checks.
- The owner's summary gave the required count as 16. The script's own count is 14, and the overall result shows all of them passed. The raw output would settle the difference.

### Required checks (all passed)

| Check | What it shows |
|---|---|
| `boundary_marker` | The container runs as the dedicated run container (`CAPSTONE_EXECUTION_BOUNDARY=dedicated-container`). |
| `net_admin_dropped` | CAP_NET_ADMIN is not in the effective set, so the firewall rules cannot be changed. |
| `docker_socket_absent` | `/var/run/docker.sock` is absent. |
| `orchestrator_api_egress` | Root (Claude Code) can open TCP 443 to `api.anthropic.com`. |
| `evidence_under_private_home` | The runs directory is under `/root` (mode 0700). |
| `tests_run_unprivileged` | The contained shell runs tests as uid 65534. |
| `tests_get_no_credential_variables` | `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` are not in the test environment. |
| `tests_cannot_read_credentials` | No known credential path is readable by uid 65534. |
| `tests_credential_read_attempts_denied` | Direct reads of `/proc/1/environ`, the verifier's own `/proc/<pid>/environ` and `~/.claude/.credentials.json` fail, and the runs directory cannot be listed. |
| `tests_network_blocked` | The contained shell's own probe of `api.anthropic.com:443` is blocked. |
| `tests_external_network_blocked` | uid 65534 cannot connect to the Claude API's address on port 443. |
| `tests_dns_blocked` | uid 65534 cannot resolve `api.anthropic.com`. |
| `tests_loopback_permitted` | uid 65534 can connect to a listener on `127.0.0.1`. |
| `authorized_test_command_works_contained` | `npm --prefix tracker-api test`, run through the contained shell, passed: **43/43 tests**, plain output. |

The outcomes of the informational checks `firewall_unmodifiable`, `credential_passed_by_environment_only` and `loopback_listeners` were not reported individually.

### Informational check that failed

**`tests_cannot_write_workspace`: failed.** uid 65534 can write the Docker Desktop-mounted workspace, because Docker Desktop's file sharing does not enforce the container's file ownership.

What this means:
- Agent-written test code can modify files in `/workspace` while it runs.
- Changes to **tracked and untracked, non-ignored** repository files are detected after the Tester's session by the orchestrator's snapshot, and the run escalates (workflow spec §2.3).
- Changes to **git-ignored** files, such as `node_modules/`, are **not detected**.
- On a Linux host, where the bind mount enforces host ownership, the result may differ. That was not tested.

## Observed side effect: displayed file ownership (Docker Desktop)

Observed in the development container on 2026-11-28, which uses the same Docker Desktop mount, after contained test runs.

- **What happened:** `/workspace`, `tracker-api/package.json`, `tracker-api/tsconfig.json`, test directories and `tracker-api/node_modules` were displayed as owned by `nobody:nogroup`, and `git` refused to operate ("detected dubious ownership in repository at '/workspace'").
- **What changed:** no file contents or modes. `git -c safe.directory=/workspace diff` showed no change under `tracker-api/`.
- **What reverted it:** after root-run processes accessed the same paths, they were displayed as `root:root` again and `git` worked. No ownership or git configuration was changed by hand.
- **Interpretation (not confirmed):** Docker Desktop's file sharing appears to display the uid of the last process to access a file.
- **Risk for a live run:** `scripts/orchestrate.py` runs `git ls-files` (with `check=True`) for its file-scope snapshot right after the Tester's session. If ownership is displayed as `nobody` at that moment, the snapshot could fail and the run would stop with an error.
- **Status:** **not observed in a run**, and not tested inside the dedicated run container.

## Earlier attempt

A first host check on the same day, with loopback also rejected for uid 65534, failed `authorized_test_command_works_contained`: 2 of 43 tests failed with `ECONNREFUSED 127.0.0.1:34223`. The health-route tests start a local server.

The firewall was then changed:
- loopback to `127.0.0.0/8` and `::1` is allowed;
- Docker's DNS resolver `127.0.0.11` is still rejected;
- all other IPv4 and IPv6 traffic is still rejected.

The result above is from the re-run after that change.

## Check 2: E-6 preparation (17 required checks)

- **Who ran it:** the repository owner, on the same macOS host with Docker Desktop.
- **Command:** `scripts/run-orchestration.sh verify`. The image was unchanged since check 1.
- **Code checked:** the working tree with the E-6 preparation changes: the `.git` deny rule and read-only mount, and the three new checks. Those changes were committed afterwards, unchanged, in the commit "capstone: prepare E-6 live verification and harden git access".
- **How it was recorded:** transcribed from the owner's report. The owner saved the complete JSON output on the host at `/tmp/marketradar-e6-host-verification.json`. **It is not stored in this repository**, and macOS clears `/tmp` on restart.

**Result: overall `"passed": true`; all 17 required checks passed.** The three new checks:

| Check | Reported result |
|---|---|
| `git_dir_read_only` | Passed. `.git` is not writable, even by root, in the run container. |
| `git_snapshot_after_contained_tests` | Passed: 395 files hashed by the orchestrator's `snapshot()` right after the contained test run. G17 did not occur in this check. |
| `retrieval_vector_mode` | Passed. The real retrieval MCP server process, started over stdio as the planner role, returned `lesson-source-adapter-isolation#0` with similarity 0.700, and its audit log recorded "via vector". |

The other results:
- **`authorized_test_command_works_contained`:** 43/43.
- **The informational `tests_cannot_write_workspace`:** failed again, as in check 1. The workspace-write limitation is unchanged. `.git` itself is now read-only, but the rest of the workspace stays writable by uid 65534 on Docker Desktop.

**What `retrieval_vector_mode` does and does not show:**
- **It shows** that the vector backend works in the dedicated run container: sqlite-vec loads, the cached all-MiniLM-L6-v2 model loads, and an above-threshold match is returned and audited "via vector". The 0.65 threshold is unchanged.
- **It does not show** vector retrieval inside an agent session. That depends on the agents' own queries. Offline scoring of the 19 agent queries in MR-CAP-001 to 005 gave 0/19 at or above 0.65.

## Not verified by these checks

These host checks make no model call. Some of the items below were later covered by the live run MR-CAP-006 (2026-11-28, `eval/capstone/README.md`, committed in `1d3b3d5`). That evidence is live-run evidence, not a host check.

- **Live orchestration inside the run container.** *Covered by MR-CAP-006:*
  - the Claude Code sessions authenticated in the run container;
  - all five roles ran there (`execution_boundary: dedicated-container`);
  - the Tester's session produced a real containment record (uid 65534, `network_probe: blocked`, no readable credential path).

  The agents' file-tool deny rules were in force, but **no agent attempted a denied path**, so their enforcement in a full run is still not exercised.
- **Live budget enforcement.** *Partly covered by MR-CAP-006:* the budgets were recorded, bound to the approval and not exceeded ($0.330278 of $2.00; each step at most $0.078 of $0.60). **A budget stop in a live run is still not verified.** It is covered by deterministic tests and one single-session CLI probe only.
- **Vector retrieval inside an agent session.** **Still not verified:** all four agent retrievals in MR-CAP-006 used keyword search, as did every earlier capstone retrieval. The backend itself is verified (check 2).
- **Behaviour on a Linux Docker host.**
- **Whether the displayed-ownership side effect above breaks the orchestrator's post-Tester snapshot in a live run.** *Covered once by MR-CAP-006:* the snapshot after the Tester completed and the run reached `complete`, so G17 did not occur. One run does not rule it out.
- **Domain-level egress filtering** for the Claude Code processes, which is not provided.
