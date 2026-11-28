#!/usr/bin/env bash
# orchestration-entrypoint.sh: entrypoint of the dedicated capstone run container
# (capstone E-1, E-3). Started by scripts/run-orchestration.sh, never by an agent.
#
# 1. As root with CAP_NET_ADMIN, install OUTPUT rules for the contained test user
#    (uid 65534), which runs Implementer-written tests
#    (scripts/contained_test_shell.py). Evaluated in this order:
#      a. REJECT to 127.0.0.11: Docker's embedded DNS resolver listens on
#         loopback and forwards queries outside the container, so it would be an
#         external channel;
#      b. ACCEPT on the loopback interface to 127.0.0.0/8 (IPv4) and ::1 (IPv6):
#         tests may talk to servers they start themselves (for example
#         app.listen(0, '127.0.0.1') in tracker-api/tests/routes/health.test.ts);
#      c. REJECT everything else, IPv4 and IPv6.
# 2. Check, as that user: loopback works, the Claude API (by an address resolved
#    as root) is refused, and DNS resolution fails.
# 3. Remove CAP_NET_ADMIN and CAP_NET_RAW from the bounding set and exec the
#    command, so nothing started afterwards (orchestrator, agents, MCP servers,
#    tests) can change the rules.
# Any failure stops the container before the command runs (fail closed).
set -euo pipefail

CONTAINED_UID="${CAPSTONE_TEST_UID:-65534}"
DOCKER_DNS="127.0.0.11"

fail() { echo "orchestration-entrypoint: $*" >&2; exit 1; }

command -v iptables >/dev/null || fail "iptables is not installed; rebuild the image (Dockerfile installs it)"
owner=( -m owner --uid-owner "$CONTAINED_UID" )
# Inserted at positions 1-3 so they precede any other OUTPUT rule, in the order a, b, c.
iptables -w -I OUTPUT 1 "${owner[@]}" -d "$DOCKER_DNS" -j REJECT \
  && iptables -w -I OUTPUT 2 "${owner[@]}" -o lo -d 127.0.0.0/8 -j ACCEPT \
  && iptables -w -I OUTPUT 3 "${owner[@]}" -j REJECT \
  || fail "could not install the IPv4 rules (is the container started with --cap-add NET_ADMIN?)"

if [ "$(cat /proc/sys/net/ipv6/conf/all/disable_ipv6 2>/dev/null || echo 1)" = "1" ]; then
  ipv6="disabled"
elif ip6tables -w -I OUTPUT 1 "${owner[@]}" -o lo -d ::1/128 -j ACCEPT 2>/dev/null \
    && ip6tables -w -I OUTPUT 2 "${owner[@]}" -j REJECT 2>/dev/null; then
  ipv6="rejected except ::1"
else
  fail "IPv6 is enabled but the IPv6 rules could not be installed"
fi

# Resolve the external probe target as root (the contained user cannot resolve
# names), and start a loopback listener as root for the contained user to reach.
api_address=$(python3 -I -c 'import socket; print(socket.getaddrinfo("api.anthropic.com", 443, type=socket.SOCK_STREAM)[0][4][0])' 2>/dev/null) \
  || fail "the run container cannot resolve api.anthropic.com, so the external probe cannot run"

probe=$(API_ADDRESS="$api_address" python3 -I - "$CONTAINED_UID" <<'PY'
import os, socket, subprocess, sys
uid = sys.argv[1]
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    check = (
        "import socket, sys\n"
        "def tcp(host, port):\n"
        "    try:\n"
        "        socket.create_connection((host, port), timeout=3).close(); return 'open'\n"
        "    except OSError:\n"
        "        return 'blocked'\n"
        "def dns():\n"
        "    try:\n"
        "        socket.getaddrinfo('api.anthropic.com', 443); return 'resolves'\n"
        "    except OSError:\n"
        "        return 'blocked'\n"
        f"print(tcp('127.0.0.1', {port}), tcp(sys.argv[1], 443), dns())\n"
    )
    out = subprocess.run(["setpriv", f"--reuid={uid}", f"--regid={uid}", "--clear-groups", "--",
                          sys.executable, "-I", "-c", check, os.environ["API_ADDRESS"]],
                         capture_output=True, text=True, timeout=30)
print(out.stdout.strip() or f"error {out.stderr.strip()[:200]}")
PY
)
read -r loopback external dns <<<"$probe"
[ "$loopback" = "open" ] || fail "the contained user cannot reach loopback after the rules were installed ($probe)"
[ "$external" = "blocked" ] || fail "the contained user can still reach the Claude API after the rules were installed ($probe)"
[ "$dns" = "blocked" ] || fail "the contained user can still resolve names after the rules were installed ($probe)"

echo "orchestration-entrypoint: contained uid $CONTAINED_UID: loopback allowed, external network and DNS blocked (IPv6 $ipv6); dropping CAP_NET_ADMIN" >&2
exec setpriv --bounding-set=-net_admin,-net_raw --inh-caps=-all -- "$@"
