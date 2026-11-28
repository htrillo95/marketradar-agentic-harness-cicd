#!/usr/bin/env python3
"""npm script shell that contains the orchestrated Tester's test run (capstone E-4).

`scripts/orchestrate.py` gives the Tester child session
`npm_config_script_shell=<this file>`. The authorized command,
`npm --prefix tracker-api test`, stays exactly the same, but npm then runs the
package's test script (`vitest run`, which executes Implementer-written test
files) through this program instead of /bin/sh:

    contained_test_shell.py -c "<script>"

Before running the script it:
1. drops from root to an unprivileged user (default `nobody`, 65534), clears
   supplementary groups and sets no_new_privs, so the tests cannot regain root
   through setuid binaries;
2. replaces the environment with a minimal allow-list, so no inherited
   variable (an API key, a token) reaches the tests;
3. checks, as the unprivileged user, that every credential path it knows of
   is unreadable, and refuses to run the tests if any is readable;
4. probes the network as the unprivileged user and records the result. When
   CAPSTONE_TEST_NETWORK_POLICY=blocked (set by scripts/run-orchestration.sh,
   which installs the firewall rule) a successful connection refuses the run.

Every decision is appended to CONTAINMENT_AUDIT_LOG (in the run's hook-audit
directory, which the unprivileged user cannot reach). The orchestrator does not
accept a Tester PASS without a `test_contained` record from the same attempt.
It never prints or records credential contents, only paths and readability.

The privilege drop needs root (CAP_SETUID/CAP_SETGID). Without it the run is
refused rather than executed uncontained.
"""

from __future__ import annotations

import ctypes
import datetime
import json
import os
import socket
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

CONTAINED_UID = int(os.environ.get("CAPSTONE_TEST_UID", "65534"))
CONTAINED_GID = int(os.environ.get("CAPSTONE_TEST_GID", "65534"))
PR_SET_NO_NEW_PRIVS = 38
PROBE_HOST = "api.anthropic.com"
PROBE_PORT = 443
PROBE_TIMEOUT_SECONDS = 3
# Variables the test process may keep. PATH carries npm's node_modules/.bin.
KEPT_VARIABLES = ("PATH", "LANG", "LC_ALL", "TZ")
# Opened as root before the privilege drop. Python opens files close-on-exec, so
# the test process does not inherit this handle.
_AUDIT_HANDLE = None


def credential_paths(environ: dict[str, str]) -> list[str]:
    """Paths of Claude authentication material and orchestration evidence."""
    home = Path(environ.get("CAPSTONE_ORCHESTRATOR_HOME") or Path.home())
    candidates = [home / ".claude" / ".credentials.json", home / ".claude.json",
                  Path("/claude-auth/.credentials.json")]
    config_dir = environ.get("CLAUDE_CONFIG_DIR")
    if config_dir:
        candidates.append(Path(config_dir) / ".credentials.json")
    runs = environ.get("ORCHESTRATION_RUN_DIR")
    if runs:
        candidates.append(Path(runs) / "run.json")
    # Any API key or OAuth token passed to the orchestrator is in its environment.
    candidates.append(Path("/proc/1/environ"))
    candidates.append(Path(f"/proc/{os.getppid()}/environ"))
    return [str(path) for path in candidates]


def _open_audit() -> None:
    global _AUDIT_HANDLE
    log = os.environ.get("CONTAINMENT_AUDIT_LOG")
    if log and _AUDIT_HANDLE is None:
        _AUDIT_HANDLE = open(log, "a", encoding="utf-8")


def _audit(record: dict) -> None:
    if _AUDIT_HANDLE is None:
        return
    record = {"timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(), **record}
    _AUDIT_HANDLE.write(json.dumps(record) + "\n")
    _AUDIT_HANDLE.flush()


def _resolve_probe(environ: dict[str, str]) -> tuple[str, int] | None:
    """Probe target, resolved as root. CAPSTONE_TEST_PROBE_ADDRESS=host:port overrides it."""
    override = environ.get("CAPSTONE_TEST_PROBE_ADDRESS")
    host, port = (override.rsplit(":", 1)[0], int(override.rsplit(":", 1)[1])) if override \
        else (PROBE_HOST, PROBE_PORT)
    try:
        return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)[0][4][0], port
    except OSError:
        return None


def _network_reachable(target: tuple[str, int] | None) -> bool | None:
    """True if a TCP connection succeeds, False if refused or blocked, None if unknown."""
    if target is None:
        return None
    try:
        with socket.create_connection(target, timeout=PROBE_TIMEOUT_SECONDS):
            return True
    except OSError:
        return False


def _refuse(reason: str, **detail) -> int:
    _audit({"event": "containment_refused", "reason": reason, **detail})
    print(f"contained_test_shell: refused: {reason}", file=sys.stderr)
    return 126


def _drop_privileges() -> None:
    os.setgroups([])
    os.setgid(CONTAINED_GID)
    os.setuid(CONTAINED_UID)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_NO_NEW_PRIVS) failed")


def main(argv: list[str]) -> int:
    try:
        _open_audit()
    except OSError as error:
        print(f"contained_test_shell: refused: cannot open the audit log: {error}", file=sys.stderr)
        return 126
    if len(argv) != 3 or argv[1] != "-c":
        return _refuse("expected to be invoked as an npm script shell: <shell> -c <script>")
    script = argv[2]
    environ = dict(os.environ)
    policy = environ.get("CAPSTONE_TEST_NETWORK_POLICY", "not_enforced")
    if os.geteuid() != 0:
        return _refuse("not running as root, so privileges cannot be dropped", script=script)

    paths = credential_paths(environ)
    probe_target = _resolve_probe(environ)  # resolved as root; the probe itself runs unprivileged
    home = tempfile.mkdtemp(prefix="contained-test-home-")
    os.chown(home, CONTAINED_UID, CONTAINED_GID)
    env = {key: environ[key] for key in KEPT_VARIABLES if key in environ}
    # No CI variable: picocolors enables ANSI colour when CI is set, which would
    # change the Vitest output the Tester reads.
    env.update({"HOME": home, "TMPDIR": "/tmp"})

    try:
        _drop_privileges()
    except OSError as error:
        return _refuse(f"privilege drop failed: {error}", script=script)

    readable = [path for path in paths if os.path.exists(path) and os.access(path, os.R_OK)]
    reachable = _network_reachable(probe_target)
    network = {True: "reachable", False: "blocked", None: "probe_unavailable"}[reachable]
    record = {"uid": os.getuid(), "gid": os.getgid(), "groups": os.getgroups(), "no_new_privs": True,
              "env_keys": sorted(env), "credential_paths_checked": paths,
              "credential_paths_readable": readable, "network_policy": policy,
              "network_probe": network, "script": script}
    if readable:
        return _refuse("credential material is readable by the contained user", **record)
    if policy == "blocked" and network != "blocked":
        return _refuse("network policy is 'blocked' but the contained user is not blocked", **record)
    _audit({"event": "test_contained", **record})
    os.execve("/bin/sh", ["sh", "-c", script], env)
    return 127  # not reached


if __name__ == "__main__":
    sys.exit(main(sys.argv))
