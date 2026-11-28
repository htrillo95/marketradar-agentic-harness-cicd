# Execution Boundary Verification: 2026-11-28

Host-side check of the capstone run container (governance v1.9.0; workflow spec E-1 to E-4).

## Provenance

- **Who ran it:** the repository owner, on their Docker host.
- **How it was recorded:** transcribed from the owner's report of the output. **The raw JSON output is not stored in this repository.**
- **Code checked:** the uncommitted working tree on branch `capstone/milestone-3-evidence` (HEAD `7e1e402` plus the execution-controls changes). The commit that will contain these scripts is not yet known.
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

## Not verified by this check

- **No live orchestration** has run inside the run container. That means the Claude Code sessions' authentication there, the agents' file-tool deny rules in a full run, and the containment record from a real Tester session.
- **Live budget enforcement.** It is covered by deterministic tests and one single-session CLI probe only.
- **Vector retrieval.** All recorded capstone retrievals used keyword fallback.
- **Behaviour on a Linux Docker host.**
- **Whether the displayed-ownership side effect above** breaks the orchestrator's post-Tester snapshot in a live run.
- **Domain-level egress filtering** for the Claude Code processes, which is not provided.
