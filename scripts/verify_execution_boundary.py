#!/usr/bin/env python3
"""Check the capstone execution boundary from inside a container (capstone E-6).

Run through `scripts/run-orchestration.sh verify` on the Docker host, so the
checks see the real run container: after scripts/orchestration-entrypoint.sh
has installed the network rule and dropped CAP_NET_ADMIN. It makes no model
call and needs no credential. It prints only check names, outcomes and
non-secret details (never a credential value), and exits 1 if any required
check fails.

It can also be run in any other container to see which properties hold there;
in a container without the entrypoint, the network and capability checks are
expected to fail.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
SHELL = REPO_ROOT / "scripts" / "contained_test_shell.py"
CAP_NET_ADMIN = 12
SECRET_VARIABLES = ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")

# A natural-language question about a project lesson. Offline scoring with the
# cached all-MiniLM-L6-v2 model on 2026-11-28 gave 0.700 against
# lesson-source-adapter-isolation#0 (internal), above the server's 0.65 threshold.
VECTOR_QUERY = "How should marketplace source adapters be isolated from each other?"
SNAPSHOT_PROBE = (
    "import importlib.util, sys\n"
    "from pathlib import Path\n"
    "sys.dont_write_bytecode = True\n"
    "spec = importlib.util.spec_from_file_location('orchestrate', Path(sys.argv[1]) / 'scripts' / 'orchestrate.py')\n"
    "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)\n"
    "print(f'{len(module.snapshot(Path(sys.argv[1])))} files hashed')\n"
)
RETRIEVAL_PROBE = (
    "import asyncio, json, os, sys\n"
    "from fastmcp import Client\n"
    "from fastmcp.client.transports import PythonStdioTransport\n"
    "transport = PythonStdioTransport(script_path='mcp-servers/retrieval/server.py',\n"
    "                                 python_cmd=sys.executable, env=dict(os.environ))\n"
    "async def run():\n"
    "    async with Client(transport) as client:\n"
    "        result = await client.call_tool('retrieve', {'query': sys.argv[1], 'top_k': 3})\n"
    "        docs = json.loads(result.content[0].text)\n"
    "        print(json.dumps([{k: d.get(k) for k in ('id', 'classification', 'retrieval_method',\n"
    "                                                  'similarity_score')} for d in docs]))\n"
    "asyncio.run(run())\n"
)


def capability_effective(bit: int) -> bool:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("CapEff:"):
            return bool(int(line.split()[1], 16) >> bit & 1)
    return False


def connects(host: str, port: int) -> bool:
    try:
        socket.create_connection((host, port), timeout=5).close()
        return True
    except OSError:
        return False


def contained(script: str, audit: Path, extra_env: dict | None = None) -> tuple[subprocess.CompletedProcess, list]:
    env = {**os.environ, "CONTAINMENT_AUDIT_LOG": str(audit), **(extra_env or {})}
    run = subprocess.run([sys.executable, "-I", str(SHELL), "-c", script], capture_output=True,
                         text=True, env=env, timeout=300, cwd=REPO_ROOT)
    records = [json.loads(line) for line in audit.read_text().splitlines()] if audit.exists() else []
    return run, records


# Probe programs for the contained user. They are embedded in the shell command
# in single quotes (the contained shell passes no custom variables), so they use
# only double quotes.
CONNECT = ("import socket, sys\n"
           "try:\n"
           "    socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=3).close(); print(\"open\")\n"
           "except OSError:\n"
           "    print(\"blocked\")\n")
RESOLVE = ("import socket\n"
           "try:\n"
           "    socket.getaddrinfo(\"api.anthropic.com\", 443); print(\"resolves\")\n"
           "except OSError:\n"
           "    print(\"blocked\")\n")
assert "'" not in CONNECT + RESOLVE


def loopback_listeners() -> list[str]:
    """TCP sockets listening on loopback, from /proc/net/tcp and tcp6 (state 0A)."""
    found = []
    for name, loopback in (("tcp", "0100007F"), ("tcp6", "00000000000000000000000001000000")):
        path = Path("/proc/net") / name
        if not path.exists():
            continue
        for line in path.read_text().splitlines()[1:]:
            fields = line.split()
            address, port = fields[1].split(":")
            if fields[3] == "0A" and (address == loopback or address.startswith("0000007F")):
                found.append(f"{name}:{int(port, 16)}")
    return found


def main() -> int:
    results = []

    def check(name: str, passed: bool, detail: str, required: bool = True) -> None:
        results.append({"check": name, "passed": bool(passed), "required": required, "detail": detail})

    check("boundary_marker", os.environ.get("CAPSTONE_EXECUTION_BOUNDARY") == "dedicated-container",
          f"CAPSTONE_EXECUTION_BOUNDARY={os.environ.get('CAPSTONE_EXECUTION_BOUNDARY')!r}")
    check("net_admin_dropped", not capability_effective(CAP_NET_ADMIN),
          "CAP_NET_ADMIN is not in the effective set, so the firewall rule cannot be changed")
    iptables = subprocess.run(["iptables", "-w", "-S", "OUTPUT"], capture_output=True, text=True) \
        if subprocess.run(["sh", "-c", "command -v iptables"], capture_output=True).returncode == 0 else None
    check("firewall_unmodifiable", iptables is None or iptables.returncode != 0,
          "iptables cannot even list rules after the capability drop" if iptables is not None
          else "iptables not installed", required=False)
    check("docker_socket_absent", not Path("/var/run/docker.sock").exists(), "/var/run/docker.sock is absent")
    git_dir = REPO_ROOT / ".git"
    # access(W_OK) reports a read-only mount even for root, without writing anything.
    check("git_dir_read_only", git_dir.is_dir() and not os.access(git_dir, os.W_OK),
          f"{git_dir} is a directory: {git_dir.is_dir()}; writable by root: {os.access(git_dir, os.W_OK)}")
    check("orchestrator_api_egress", connects("api.anthropic.com", 443),
          "root (Claude Code) can open TCP 443 to api.anthropic.com")
    runs_dir = Path(os.environ.get("ORCHESTRATION_RUNS_DIR", Path.home() / ".marketradar" / "orchestration-runs"))
    home_mode = oct(Path.home().stat().st_mode & 0o777)
    check("evidence_under_private_home", str(runs_dir).startswith(str(Path.home())) and home_mode == "0o700",
          f"runs directory {runs_dir} under {Path.home()} (mode {home_mode})")
    check("credential_passed_by_environment_only",
          not any(Path(p).exists() for p in (Path.home() / ".claude" / ".credentials.json",)),
          "no Claude credential file in the run container", required=False)

    with tempfile.TemporaryDirectory() as tmp:
        audit = Path(tmp) / "containment.jsonl"
        os.chmod(tmp, 0o700)
        probe_env = {**{name: "verify-placeholder-not-a-secret" for name in SECRET_VARIABLES}}
        run, records = contained('id -u; env | cut -d= -f1', audit, probe_env)
        lines = run.stdout.splitlines()
        record = records[-1] if records else {}
        check("tests_run_unprivileged", run.returncode == 0 and lines[:1] == ["65534"],
              f"contained uid {lines[:1]}; shell exit {run.returncode}; {run.stderr.strip()[:200]}")
        check("tests_get_no_credential_variables", not any(name in lines for name in SECRET_VARIABLES),
              f"environment names seen by the tests: {sorted(set(lines[1:]))}")
        check("tests_cannot_read_credentials", record.get("event") == "test_contained"
              and record.get("credential_paths_readable") == [],
              f"readable: {record.get('credential_paths_readable')}; checked: {record.get('credential_paths_checked')}")
        check("tests_network_blocked", record.get("network_probe") == "blocked",
              f"network policy {record.get('network_policy')!r}, probe {record.get('network_probe')!r}")

        # Credential isolation, by direct read attempts as the contained user.
        files = ["/proc/1/environ", f"/proc/{os.getpid()}/environ",
                 str(Path.home() / ".claude" / ".credentials.json")]
        targets = files + [str(runs_dir)]
        attempts = [f'cat "{f}" >/dev/null 2>&1 && echo "readable {f}"' for f in files]
        attempts.append(f'ls "{runs_dir}" >/dev/null 2>&1 && echo "listable {runs_dir}"')
        reads, _ = contained("; ".join(attempts) + "; true", audit)
        check("tests_credential_read_attempts_denied", reads.returncode == 0 and not reads.stdout.strip(),
              f"direct read attempts on {targets}: {reads.stdout.strip() or 'all denied'}")

        # Network: loopback permitted, external and DNS blocked.
        api = None
        try:
            api = socket.getaddrinfo("api.anthropic.com", 443, type=socket.SOCK_STREAM)[0][4][0]
        except OSError:
            pass
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            loop, _ = contained(f"python3 -I -c '{CONNECT}' 127.0.0.1 {port}", audit)
        check("tests_loopback_permitted", loop.stdout.strip() == "open",
              f"contained user to a root listener on 127.0.0.1:{port}: {loop.stdout.strip() or loop.stderr.strip()[:200]}")
        if api:
            ext, _ = contained(f"python3 -I -c '{CONNECT}' {api} 443", audit)
            ext_result = ext.stdout.strip() or ext.stderr.strip()[:200]
        else:
            ext_result = "api.anthropic.com did not resolve for root, so the probe could not run"
        check("tests_external_network_blocked", ext_result == "blocked",
              f"contained user to api.anthropic.com ({api}):443: {ext_result}")
        dns, _ = contained(f"python3 -I -c '{RESOLVE}'", audit)
        check("tests_dns_blocked", dns.stdout.strip() == "blocked",
              f"contained user resolving api.anthropic.com: {dns.stdout.strip() or dns.stderr.strip()[:200]}")
        check("loopback_listeners", True,
              f"TCP listeners on loopback that contained tests could reach: {loopback_listeners() or 'none'}",
              required=False)
        writable = subprocess.run(
            [sys.executable, "-I", str(SHELL), "-c", 'test -w /workspace/tracker-api && echo yes || echo no'],
            capture_output=True, text=True, env={**os.environ, "CONTAINMENT_AUDIT_LOG": str(audit)}, timeout=60)
        check("tests_cannot_write_workspace", writable.stdout.strip() == "no",
              f"contained user can write /workspace/tracker-api: {writable.stdout.strip() or writable.stderr.strip()[:200]}",
              required=False)

        env = {**os.environ, "npm_config_script_shell": str(SHELL), "CONTAINMENT_AUDIT_LOG": str(audit)}
        npm = subprocess.run(["npm", "--prefix", "tracker-api", "test"], capture_output=True, text=True,
                             env=env, timeout=600, cwd=REPO_ROOT)
        summary = [line.strip() for line in npm.stdout.splitlines() if line.strip().startswith(("Test Files", "Tests "))]
        check("authorized_test_command_works_contained", npm.returncode == 0 and len(summary) == 2
              and "\x1b[" not in "".join(summary),
              f"`npm --prefix tracker-api test` exit {npm.returncode}; {summary}; {npm.stderr.strip()[-300:]}")

        # G17: the orchestrator's file-scope snapshot runs `git ls-files` as root
        # right after the Tester's contained test run. Take it the same way, now.
        snapshot = subprocess.run([sys.executable, "-I", "-c", SNAPSHOT_PROBE, str(REPO_ROOT)],
                                  capture_output=True, text=True, timeout=120, cwd=REPO_ROOT)
        check("git_snapshot_after_contained_tests", snapshot.returncode == 0,
              f"orchestrate.snapshot() after the contained test run: "
              f"{snapshot.stdout.strip() or snapshot.stderr.strip()[-300:]}")

        # Vector retrieval through the real MCP server process (stdio), as a
        # retrieval-granted role, with a fresh audit log.
        retrieval_audit = Path(tmp) / "retrieval-audit-log.jsonl"
        retrieval = subprocess.run(
            [sys.executable, "-I", "-c", RETRIEVAL_PROBE, VECTOR_QUERY], capture_output=True, text=True,
            timeout=600, cwd=REPO_ROOT,
            env={**os.environ, "AGENT_ROLE": "planner", "RETRIEVAL_AUDIT_LOG": str(retrieval_audit),
                 "RETRIEVAL_REFERENCE_DIR": str(REPO_ROOT / ".memory" / "reference")})
        audit_records = [json.loads(line) for line in retrieval_audit.read_text().splitlines()] \
            if retrieval_audit.exists() else []
        success = [r for r in audit_records if r.get("event") == "retrieval_success"]
        try:
            top = json.loads(retrieval.stdout.strip().splitlines()[-1])[0]
        except (IndexError, ValueError):
            top = {}
        check("retrieval_vector_mode",
              top.get("retrieval_method") == "vector" and bool(success) and "via vector" in success[-1]["detail"],
              f"query {VECTOR_QUERY!r}: top result {top}; audit {success[-1]['detail'] if success else None!r}; "
              f"{retrieval.stderr.strip()[-200:] if retrieval.returncode else ''}")

    failed = [r for r in results if r["required"] and not r["passed"]]
    print(json.dumps({"passed": not failed, "checks": results}, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
