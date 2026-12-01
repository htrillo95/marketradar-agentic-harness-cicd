#!/usr/bin/env bash
# One timed run of the deterministic dependency-audit script on npm-before inputs.
# Usage: run_deterministic.sh <N>
set -u
M=/tmp/criterion8-measurement/20261201T025818Z
N="${1:?run number}"
D="$M/deterministic-$N"
if [ -e "$D" ]; then echo "refusing: $D already exists" >&2; exit 3; fi
mkdir -p "$D"
cd /workspace || exit 1
IN="$M/npm-before"
sha256sum "$IN/audit-api.json" "$IN/audit-client.json" "$IN/outdated-api.json" "$IN/outdated-client.json" \
  tracker-api/package-lock.json tracker-client/package-lock.json > "$D/inputs.sha256"
CMD=(python3 scripts/audit_dependencies_deterministic.py
  --audit-api "$IN/audit-api.json" --audit-client "$IN/audit-client.json"
  --outdated-api "$IN/outdated-api.json" --outdated-client "$IN/outdated-client.json"
  --lock-api tracker-api/package-lock.json --lock-client tracker-client/package-lock.json
  --output "$D/dependency-audit-report.json" --report "$D/dependency-audit-report.md")
printf '%q ' "${CMD[@]}" > "$D/command.txt"; echo >> "$D/command.txt"
S=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ); SN=$(date +%s%N)
"${CMD[@]}" > "$D/stdout.txt" 2> "$D/stderr.txt"
RC=$?
EN=$(date +%s%N); E=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
printf 'start=%s\nend=%s\nwall_clock_ms=%s\nexit_code=%s\n' "$S" "$E" "$(( (EN-SN)/1000000 )).$(printf '%03d' $(( ((EN-SN)/1000) % 1000 )))" "$RC" | tee "$D/timing.txt"
(cd "$D" && sha256sum command.txt timing.txt stdout.txt stderr.txt inputs.sha256 dependency-audit-report.json dependency-audit-report.md > "deterministic-$N.sha256")
