#!/usr/bin/env bash
# Runs one dependency-auditor measurement session with the exact agent-1 configuration.
# Usage: run_auditor_session.sh <N>
set -u
M=/tmp/criterion8-measurement/20261201T025818Z
N="${1:?session number}"
A="$M/agent-$N"
if [ -e "$A" ]; then echo "refusing: $A already exists" >&2; exit 3; fi
mkdir -p "$A"
cd /workspace || exit 1
ALLOWED="Read,Grep,Glob,Bash(npm audit --json --prefix tracker-api),Bash(npm audit --json --prefix tracker-client),Bash(npm outdated --json --prefix tracker-api),Bash(npm outdated --json --prefix tracker-client)"
DIS="Edit,Write,NotebookEdit,WebFetch,WebSearch,Agent,Skill"
PROMPT="Run the dependency audit and return your report."
printf '%s\n' "AGENT_ROLE=dependency-auditor BASH_AUDIT_LOG=$A/bash-audit-log.jsonl claude -p \"$PROMPT\" --agent dependency-auditor --model claude-sonnet-5-5 --permission-mode dontAsk --allowedTools \"$ALLOWED\" --disallowedTools \"$DIS\" --mcp-config '{\"mcpServers\":{}}' --strict-mcp-config --no-session-persistence --verbose --output-format stream-json --max-budget-usd 0.60" > "$A/command.txt"
S=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ); SN=$(date +%s%3N)
AGENT_ROLE=dependency-auditor BASH_AUDIT_LOG="$A/bash-audit-log.jsonl" claude -p "$PROMPT" \
  --agent dependency-auditor --model claude-sonnet-5-5 --permission-mode dontAsk \
  --allowedTools "$ALLOWED" --disallowedTools "$DIS" \
  --mcp-config '{"mcpServers":{}}' --strict-mcp-config \
  --no-session-persistence --verbose --output-format stream-json \
  --max-budget-usd 0.60 > "$A/transcript.jsonl" 2> "$A/stderr.txt"
RC=$?
EN=$(date +%s%3N); E=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
printf 'start=%s\nend=%s\nwall_clock_ms=%s\nexit_code=%s\n' "$S" "$E" $((EN-SN)) "$RC" | tee "$A/timing.txt"
