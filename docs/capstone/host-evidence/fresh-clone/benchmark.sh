#!/usr/bin/env bash
set -euo pipefail

START=$(date +%s)
trap 'rc=$?; echo "Total elapsed: $(($(date +%s)-START)) seconds"; echo "Final exit code: $rc"' EXIT

export AGENT_IMAGE=marketradar-fresh-test-v2:latest
export MARKETRADAR_RUNS_DIR="$HOME/marketradar-fresh-clone-test-v2-runs"

unset ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN

echo "=== STEP 1: Fresh clone ==="
time git clone -b capstone/milestone-3-evidence \
  https://github.com/htrillo95/marketradar-agentic-harness-cicd.git \
  "$HOME/marketradar-fresh-clone-test-v2"

cd "$HOME/marketradar-fresh-clone-test-v2"
git rev-parse HEAD

echo "=== STEP 2: Uncached Docker build ==="
time docker build --no-cache --pull -t "$AGENT_IMAGE" .

echo "=== STEP 3: Install API dependencies ==="
time docker run --rm -v "$PWD":/workspace \
  -w /workspace "$AGENT_IMAGE" npm --prefix tracker-api ci

echo "=== STEP 4: Evaluation and policy tests ==="
time docker run --rm -v "$PWD":/workspace \
  -w /workspace "$AGENT_IMAGE" \
  python -m pytest \
  eval/test_deterministic.py \
  eval/test_deterministic_router.py \
  eval/test_deterministic_step.py \
  eval/test_deterministic_dependency_audit.py \
  eval/test_orchestration.py \
  eval/test_orchestrated_run_evaluator.py \
  eval/test_policy.py \
  eval/test_governed_files.py -q

echo "=== STEP 5: Pipeline integrity ==="
time docker run --rm -v "$PWD":/workspace \
  -w /workspace "$AGENT_IMAGE" \
  python3 scripts/check-pipeline-integrity.py

echo "=== STEP 6: Host verification ==="
time scripts/run-orchestration.sh verify </dev/null

echo "=== STEP 7: Preserved evidence evaluation ==="
time docker run --rm -v "$PWD":/workspace \
  -w /workspace "$AGENT_IMAGE" \
  python3 eval/capstone/evaluate_orchestrated_run.py \
  eval/capstone/evidence/MR-CAP-006-20261128T204608Z

echo "=== QUICKSTART COMPLETED SUCCESSFULLY ==="
