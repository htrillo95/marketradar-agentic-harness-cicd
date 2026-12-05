#!/usr/bin/env bash
# run-orchestration.sh: run one capstone orchestration command inside a
# dedicated, short-lived container (capstone E-1 to E-3). Run it on the Docker
# host, never from inside a container: it needs the docker CLI, and no
# container is given the Docker socket (governance D15).
#
# Usage (from the repository root on the host):
#   export CLAUDE_CODE_OAUTH_TOKEN=...   # from `claude setup-token`, or
#   export ANTHROPIC_API_KEY=...         # exactly one of the two
#   scripts/run-orchestration.sh plan --task eval/fixtures/<task>.json --review
#   scripts/run-orchestration.sh approve --run-dir /root/.marketradar/orchestration-runs/<run-id> --approved-by <name>
#   scripts/run-orchestration.sh run --run-dir /root/.marketradar/orchestration-runs/<run-id>
#   scripts/run-orchestration.sh status --run-dir /root/.marketradar/orchestration-runs/<run-id>
#   scripts/run-orchestration.sh verify  # boundary checks only; no model call, no credential needed
#
# Boundary of each container (reuses the course image and run-agent.sh's
# mount conventions):
# - Filesystem: the repository read-write at /workspace (the Implementer edits
#   it), except .git, which is read-only; .memory/knowledge and .memory/reference read-only; run evidence in a
#   host directory mounted under /root (mode 0700), out of reach of the
#   contained test user. No other host path, no Docker socket, no published
#   ports, no Slack or Gmail credentials, and the image entrypoint that
#   registers Slack and Gmail MCP servers is replaced.
# - Credentials: only the one Claude credential variable, passed by name so its
#   value never appears on a command line. No credential file is mounted.
#   Agents' file tools are denied /proc and ~/.claude (scripts/orchestrate.py,
#   protected_paths()); the contained tests get a scrubbed environment as an
#   unprivileged user, so they cannot read it either.
# - Network: the container keeps general egress, because Claude Code needs the
#   Claude API. The contained test user is blocked from all network access by
#   an iptables owner rule installed by scripts/orchestration-entrypoint.sh,
#   which then drops CAP_NET_ADMIN before anything else runs. Non-essential
#   Claude Code traffic is disabled. Domain-level filtering of the Claude Code
#   processes themselves is NOT provided (it would need an egress proxy).
# - Privileges: no-new-privileges; CAP_NET_ADMIN only for the entrypoint.
set -euo pipefail

COMMAND="${1:?Usage: run-orchestration.sh plan|approve|run|status|verify [orchestrate.py arguments]}"
shift

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${AGENT_IMAGE:-agentic_engineer_4}"
HOST_RUNS_DIR="${MARKETRADAR_RUNS_DIR:-$HOME/.marketradar/orchestration-runs}"
CONTAINER_RUNS_DIR="/root/.marketradar/orchestration-runs"

if [ -f /.dockerenv ]; then
  echo "run-orchestration.sh runs on the Docker host, not inside a container." >&2
  exit 1
fi

CREDENTIAL=()
[ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && CREDENTIAL+=( -e CLAUDE_CODE_OAUTH_TOKEN )
[ -n "${ANTHROPIC_API_KEY:-}" ] && CREDENTIAL+=( -e ANTHROPIC_API_KEY )
case "$COMMAND" in
  plan|run)
    if [ "${#CREDENTIAL[@]}" -ne 2 ]; then
      echo "Set exactly one of CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY in this shell." >&2
      exit 1
    fi
    ;;
  approve|status|verify)
    CREDENTIAL=()  # no model call: pass no credential at all
    ;;
  *)
    echo "Unknown command: $COMMAND" >&2
    exit 1
    ;;
esac

mkdir -p "$HOST_RUNS_DIR"

# .git is mounted read-only over the read-write workspace, so neither agents
# nor the contained tests (which can write the workspace on Docker Desktop) can
# plant hooks or config that would run at the owner's next git command. The
# orchestrator only reads git (`git ls-files` for its file-scope snapshot).
if [ ! -d "${REPO_ROOT}/.git" ]; then
  echo "${REPO_ROOT}/.git is not a directory (worktree or submodule checkout?); it cannot be mounted read-only." >&2
  exit 1
fi

ARGS=( run --rm -i
  --cap-add NET_ADMIN
  --security-opt no-new-privileges
  --entrypoint /workspace/scripts/orchestration-entrypoint.sh
  -w /workspace
  -v "${REPO_ROOT}:/workspace:rw"
  -v "${REPO_ROOT}/.git:/workspace/.git:ro"
  -v "${REPO_ROOT}/.memory/knowledge:/workspace/.memory/knowledge:ro"
  -v "${REPO_ROOT}/.memory/reference:/workspace/.memory/reference:ro"
  -v "${HOST_RUNS_DIR}:${CONTAINER_RUNS_DIR}"
  -e "ORCHESTRATION_RUNS_DIR=${CONTAINER_RUNS_DIR}"
  -e "CAPSTONE_EXECUTION_BOUNDARY=dedicated-container"
  -e "CAPSTONE_TEST_NETWORK_POLICY=blocked"
  -e "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1"
)
# The guarded expansion keeps macOS bash 3.2 (set -u, empty array) working.
ARGS+=( ${CREDENTIAL[@]+"${CREDENTIAL[@]}"} )

if [ "$COMMAND" = "verify" ]; then
  ARGS+=( "$IMAGE" python3 scripts/verify_execution_boundary.py )
else
  ARGS+=( "$IMAGE" python3 scripts/orchestrate.py "$COMMAND" "$@" )
fi

echo "Launching capstone run container: image=${IMAGE}, command=${COMMAND}, runs=${HOST_RUNS_DIR}" >&2
exec docker "${ARGS[@]}"
