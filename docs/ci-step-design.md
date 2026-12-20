# CI Agentic Step Design

Module 4.2, Try It: Identify and Classify Agentic Steps to Add. Target codebase: MarketRadar.

This document classifies three CI steps as gating or advisory. It describes what exists in the repository today and marks what does not exist yet. The Evaluation Harness job (`eval-gate`) described in Step 2 was added to `.github/workflows/ci.yml` in Module 4.2 ("Evaluation Harness as a Gating Job").

## Current workflow (as of this document)

`.github/workflows/ci.yml` defines these jobs:

| Job | Name | What it runs | Gate behaviour |
|---|---|---|---|
| `change-type-check` | Change Classifier | `git diff --name-only` against the PR base (or `HEAD~1` on push); emits `changed-files`, `requires-governed-check`, `touches-policy` and `agent-affecting` | Not a gate |
| `pipeline-integrity` | Pipeline Integrity Check | `python scripts/check-pipeline-integrity.py` on the runner (PyYAML only, no Docker build, no `needs`): fails if `policy-gate`, `eval-gate` or `pipeline-integrity` is missing or has a job-level `continue-on-error` other than absent or boolean `false`, if `audit-trail` is missing or its `if` is not exactly `always()` (optionally wrapped in `${{ }}`; compound conditions are rejected), or if `change-type-check` is missing; uploads `pipeline-integrity-report.json` as the `pipeline-integrity-report` artifact | Gating (no `continue-on-error`) |
| `policy-gate` | Policy Test Suite | `python -m pytest eval/test_policy.py -v` in the course image, workspace mounted read-only | Gating (no `continue-on-error`) |
| `eval-gate` | Evaluation Harness | Deterministic pytest in Docker (gating) and the Module 3 rubric judge via OpenRouter (advisory step) on agent-affecting changes; a skip notice on documentation-only changes | Gating (deterministic step); rubric step `continue-on-error: true` |
| `governed-file-gate` | Governed File Check | `python -m pytest eval/test_governed_files.py -v`, only when governed files changed | Gating when it runs |
| `advisory-review` | Advisory Code Review | `python scripts/run-reviewer.py` in the course image, which runs `claude -p --agent marketradar-code-reviewer` with only the retrieval MCP server registered, then posts the review as a PR comment with `gh pr comment`; pull requests only; job-scoped `permissions: contents: read, pull-requests: write` | Advisory (`continue-on-error: true`; the comment step also has `continue-on-error: true`) |
| `audit-trail` | Audit Trail | `scripts/build-audit-trail.py` over the downloaded artifacts (including the pipeline integrity result and report); writes the job summary and, on `pull_request` events, posts a concise PR comment with `gh pr comment` after the artifact upload; job-scoped `permissions: contents: read, pull-requests: write` | Always runs (`if: always()`); the comment step has `continue-on-error: true` |

Gaps found while inspecting the repository:

- **The Pipeline Integrity job checks the pull request's own `ci.yml`.** `pipeline-integrity` (Pipeline Integrity Check) reads the workflow file and `scripts/check-pipeline-integrity.py` from the commit under test. Requiring the "Pipeline Integrity Check" status check in branch protection blocks a pull request that deletes the job or renames its check, because the required status never reports. It does not block a pull request that weakens the job's steps or `scripts/check-pipeline-integrity.py` itself, because the weakened job still reports success; such changes rely on human review. Branch protection on `main` requires "Pipeline Integrity Check" alongside "Policy Test Suite" and "Evaluation Harness" (reported by the repository owner from GitHub settings; see "Pipeline Integrity Check: recorded evidence" below).
- **No job sets `timeout-minutes`**, so GitHub's default job timeout applies.
- **The workflow has no workflow-level `permissions:` block.** Every job receives a `GITHUB_TOKEN`; jobs without a `permissions:` block get the repository's default token permissions. Only `advisory-review` and `audit-trail` declare job-level permissions, each `contents: read` and `pull-requests: write`; no other job and no workflow-level block does. Whether the other jobs' tokens can write depends on the repository's default token setting, which has not been verified here.

Classification rule used below: a step is **gating** only if it is deterministic and has been run repeatedly with stable results; a model-backed step, or one that has not been shown to be stable, is **advisory**.

## Step 1: Policy Test Suite

- **What it does:** Checks that `docs/governance-policy.md` and the enforcement artifacts agree. `eval/test_policy.py` parses each role's MCP operation table, classification ceiling, `run-tests` skill scope and container-permission line from the policy, and compares them with `mcp-servers/storage/allow-list.json`, `mcp-servers/retrieval/allow-list.json`, `.claude/skills/run-tests/SKILL.md`, the agent definitions in `.claude/agents/`, the PreToolUse hooks (`scripts/enforce_skill_scope.py`, `scripts/enforce_bash_scope.py`) and `scripts/run-agent.sh` (run with a fake `docker`). It also makes in-memory MCP calls against both servers and checks audit-record fields, and checks the CI workflow's own properties. Mismatches are reported as overgrants and missing grants.
- **Input:** The repository at the commit under test, mounted read-only into the course image (`agentic_engineer_4`, built in the job).
- **Output:** pytest exit code; `policy-report.json` (pytest JSON report) uploaded as the `policy-report` artifact; the job result is passed to the audit trail.
- **Classification: gating.** Every check is deterministic: no model call, no network, no clock dependence. Local runs on 2026-11-10 returned 185 passed in 2.4–2.6 s, and the suite has caught every planted fault tried in this repository (allow-list overgrants and missing grants, policy-only edits, launcher changes, skill-scope changes). A failure means the policy and the enforcement disagree, which must block a merge. The step is already wired without `continue-on-error`.
- **Time limit:** 5 minutes for the test step. Measured runtime is under 3 seconds; the limit leaves room for a slow runner without hiding a hang. The job also builds the course image, whose build time on GitHub runners has not been measured here. No timeout is configured today.
- **Credentials:** None. The tests make no API calls and need no secrets. The job only needs to read the repository.

## Step 2: Evaluation Harness

- **What it does:** Runs the repository's existing stable deterministic checks (gating step):
  - `eval/test_deterministic.py`: the handoff validator CLI accepts a valid handoff; the policy states the least-privilege default; required directories exist.
  - `eval/test_deterministic_router.py`: the deterministic task router (`scripts/route_task_deterministic.py`) routes paths to the expected roles.
  - `eval/test_deterministic_step.py`: the deterministic handoff validator (`scripts/validate_handoff_deterministic.py`, ADR-001) accepts holdout handoffs and rejects empty, whitespace-only and missing required fields.
  - `eval/test_deterministic_dependency_audit.py`: the deterministic dependency audit report (`scripts/audit_dependencies_deterministic.py`) parses recorded `npm audit --json` / `npm outdated --json` fixtures from `eval/fixtures/dependency-audit/`, reports unreadable or error inputs as errors rather than zero counts, and produces byte-identical output across runs. It does not run npm.

  It then runs, as a separate advisory step, the Module 3 rubric suite `eval/module3/test_rubric_suite.py --judge openrouter` against the recorded `eval/module3/evidence/development-run.json`. That manifest is the recorded Module 3 development run: it is **not** this change's agent output and **not** the holdout set, so the rubric step does not evaluate the change under test. The suite runs its own deterministic pre-check first and calls the judge only if that passes. With the current evidence the pre-check fails (`execution_health`: 74,566 tokens against a 40,000 limit), so the judge is not called and the step reports a failure that does not fail the job.

  **Not included:**
  - `eval/test_rubric_suite.py` is a placeholder. It checks that two documents contain particular words; it is not a rubric evaluation and must not be reported as one.
- **Input:** The `agent-affecting` output of the Change Classifier and the repository at the commit under test, mounted read-only into the course image. The job runs its checks only when `agent-affecting` is `true` (changes under `.claude/`, `.agents/`, `.skills/`, `mcp-servers/`, `eval/`, `scripts/`, `.github/workflows/`, or to `docs/governance-policy.md`, `docs/routing-and-tool-grant-map.md`, `CLAUDE.md`, `Dockerfile`, `docker-entrypoint.sh`, `requirements.txt`). Otherwise it prints a skip notice and passes, so the job has no job-level condition and reports a status on every run. It `needs: policy-gate`, so the Policy Test Suite stays the first gate.
- **Output:** The deterministic step's pytest exit code and `deterministic-report.json` (pytest JSON report for the seven files: `eval/test_deterministic.py`, `eval/test_deterministic_router.py`, `eval/test_deterministic_step.py`, `eval/test_deterministic_dependency_audit.py`, `eval/test_orchestration.py`, `eval/test_orchestrated_run_evaluator.py` and `eval/test_capstone_rubric_scorer.py`). The rubric step writes `rubric-report.json` (deterministic pre-check result, whether the rubric ran, scores and pass/fail if it did, and the reason if it did not). Both reports are uploaded with `if: always()` and `if-no-files-found: ignore` as the `eval-reports` artifact. The job result and both step outcomes are passed to the audit trail.
- **Classification: gating for the deterministic step; advisory for the rubric step.** The deterministic checks have no model or network dependency and are stable: a local run on 2026-11-10 returned 15 passed in under 0.1 s for these three files. With `eval/test_deterministic_dependency_audit.py` added, a local run of the four files on 2026-11-17 returned 51 passed. The step has no `continue-on-error`, so a failure fails the job. The rubric step is model-backed, has not been shown to give stable scores, and evaluates recorded evidence rather than the change, so it has `continue-on-error: true` and runs only if the deterministic step succeeded.
- **Time limit:** 5 minutes for the deterministic step (measured runtime well under 1 second) and 5 minutes for the rubric step, which sets a 120-second timeout on its single OpenRouter request. No timeout is configured in the workflow today. The job also builds the course image.
- **Credentials:** `OPENROUTER_API_KEY` only, and only for the rubric step:
  - Stored as a repository secret and exposed only in the `env:` of the "Run rubric evaluation (advisory)" step, not at job or workflow level; passed into the container by name (`-e OPENROUTER_API_KEY`). The judge code never logs it.
  - Optional repository variable `OPENROUTER_MODEL` selects the judge model; if unset, the code's default slug is used, which has not been verified against OpenRouter's model list.
  - The deterministic step has no `env:` and needs no key.
  - If the key is missing (for example on fork PRs) and the deterministic pre-check passes, the judge raises an error and the rubric step fails without failing the job. With the current evidence the pre-check fails first, so the judge, and the key, are never used.

## Step 3: Automated Code Review

- **What it does:** `scripts/run-reviewer.py` reviews the files changed in the pull request by running the `marketradar-code-reviewer` Claude Code subagent non-interactively: `claude -p <prompt> --agent marketradar-code-reviewer --mcp-config <tmp config> --strict-mcp-config --allowedTools Read,Grep,Glob,mcp__retrieval__retrieve --disallowedTools Bash,Edit,Write,NotebookEdit,WebFetch,WebSearch --output-format json --max-turns 20` (plus `--model` if `ANTHROPIC_MODEL` is set). The script reads `CHANGED_FILES` (from the Change Classifier), selects only text-like files (up to 20,000 characters per file and 60,000 in total), and lists their paths in the prompt; it does not embed file contents, so the subagent reads the files itself. The prompt asks for at most 5 findings (severity, file, what, why, fix) and no invented issues. The MCP config is written to a temporary directory outside `/out` and registers only the retrieval MCP server (`mcp-servers/retrieval/server.py`) with `AGENT_ROLE=reviewer`; `--strict-mcp-config` keeps the image-level Slack and Gmail MCP servers from loading. The temporary config directory is deleted after the run. If `ANTHROPIC_API_KEY` is missing, there are no reviewable files, the subagent run fails (non-zero exit, timeout, missing `claude` CLI, unparseable output), or the CLI reports an error result (`is_error: true`, a `subtype` other than `success`, or an empty `result`), it writes an explanatory note instead of a review and does not claim a review was produced. It always exits 0, including on unexpected exceptions.
- **Input:** The changed-file list from the Change Classifier, passed to the step through `env:` (`CHANGED_FILES`) and into the container by name (`-e CHANGED_FILES`), so PR-controlled filenames are never interpolated into the `run:` script. The repository is mounted read-only (this includes `.memory/`, which the subagent and the retrieval server can read). The job runs only for `pull_request` events.
- **Output:**
  - `/out/review-output.md`: a header line stating that the review was generated by the `marketradar-code-reviewer` Claude Code subagent and is advisory (does not block merge), followed by the review. If the subagent did not produce a review, including when the CLI returns an error result, the header says that the subagent did not produce a review instead; the CLI's error text is shown only as a short, truncated, quoted diagnostic and is never presented as a review.
  - `/out/review-audit.json`: which files were included or skipped and why, whether a key was present, that the exit behaviour is always zero, a `reviewer` block (mechanism, whether it ran, exit code, `is_error`, `num_turns`, `total_cost_usd`, error, for example `claude_reported_error: error_max_turns`) and an `mcp` block (servers configured, which is `["retrieval"]` only if the `claude` process actually started, `agent_role`, and the retrieval audit log's presence and record count, computed from the file on disk after the run).
  - `/out/mcp-audit/retrieval-audit-log.jsonl`: the retrieval server's audit log. It exists only if the agent actually called the retrieval tool; the audit JSON never reports an MCP call that is not in this log.
  - These are uploaded together as the `advisory-review` artifact. A separate "Post review comment" step then posts `review-output.md` to the pull request with `gh pr comment --body-file ci-out/review-output.md`. The job result is passed to the audit trail.
- **Classification: advisory.** Model output is non-deterministic, and the review has not been evaluated for accuracy or consistency in this repository. A false positive must not block a merge, and a model outage must not fail the pipeline. This is enforced three times: the script always exits 0, the comment step has `continue-on-error: true`, and the job has `continue-on-error: true`. It must not be a required status check.
- **Time limit:** 15 minutes for the job, including the course-image build. The script sets a 600-second timeout on the `claude` subprocess and limits the subagent to 20 turns, which leaves about 5 minutes for the image build, the comment and the upload. This is a target only: no `timeout-minutes` is configured today.
- **Credentials:** `ANTHROPIC_API_KEY` and the job's `GITHUB_TOKEN`, following least privilege:
  - `ANTHROPIC_API_KEY` is stored as a repository secret and exposed only in the `env:` of the single "Run advisory agentic review" step, not at job or workflow level. It is passed into the container by name (`-e ANTHROPIC_API_KEY`) and used only by the `claude` CLI; the script never writes it to any output. The workspace is mounted read-only and the only writable mount is the output directory.
  - Every job receives a `GITHUB_TOKEN`. This job and the `audit-trail` job each declare `permissions: contents: read, pull-requests: write` and are the only jobs that explicitly request `pull-requests: write`; the other jobs get the repository's default token permissions, so whether they can write depends on the repository's default token setting (unverified).
  - The "Post review comment" step and the `audit-trail` job's "Post audit summary comment" step are the only steps that reference the token explicitly, each as `GH_TOKEN` in its `env:`. The review comment step runs on the runner, outside the reviewer container. `actions/checkout` also uses the token to fetch the repository, but with `persist-credentials: false` it is not stored in `.git/config`, so the subagent cannot read it through the read-only workspace mount.
  - `ANTHROPIC_API_KEY` is not available to the policy, Evaluation Harness, governed-file or audit-trail jobs.
  - GitHub does not pass secrets to workflows triggered from forks, and fork PRs get a read-only `GITHUB_TOKEN`. On fork PRs the script writes the "no review performed" note instead of a review, and the comment step fails without failing anything.
  - Recommended, not yet applied: use a key dedicated to CI review with a spend limit.

## Pipeline Integrity Check: recorded evidence (Module 4.2 Exercise 1)

Observed in GitHub by the repository owner (not inspected from the development environment):

- GitHub Actions workflow run #10 for commit `3f881bb` ("ci: add pipeline integrity gate") completed successfully.
- The Pipeline Integrity Check (`pipeline-integrity`) job passed.
- Branch protection on `main` requires Pipeline Integrity Check, Policy Test Suite and Evaluation Harness as status checks.
- The audit-trail job summary for that run lists `pipeline_integrity` with kind `gating`, status `success` and raw result `success`.

Verified locally in the development environment:

- `scripts/check-pipeline-integrity.py` exits 1 with a named error in its JSON report when a gate is weakened. The regression tests in `eval/test_policy.py` (tests named `test_pipeline_integrity_*`) cover:
  - removing the `change-type-check` or `pipeline-integrity` job;
  - job-level `continue-on-error` on `policy-gate`, `eval-gate` or `pipeline-integrity` set to anything other than absent or boolean `false`, including `true`, quoted strings such as `"true"` and `"false"`, `${{ }}` expressions, `0`, `1`, null, lists and maps;
  - an `audit-trail` `if` that is not exactly `always()`, including negated (`!always()`) and compound (`always() && ...`, `always() || false`) conditions, a missing `if`, and non-string values;
  - missing or malformed workflow files (invalid YAML, or a top level or `jobs` value that is not a mapping), which fail without a traceback.
- Two runs on the same input produce byte-identical reports.
- Full local test suite: `python -m pytest eval/ -q` reported 348 passed.

These results do not change the limitation above: a pull request that weakens the job's steps or `scripts/check-pipeline-integrity.py` itself still reports success and relies on human review.

### Evaluation Harness in run #10

Observed in GitHub by the repository owner (not inspected from the development environment), for the same run #10 on commit `3f881bb`:

- The Evaluation Harness (`eval-gate`) job passed, taking approximately 4 minutes 2 seconds (the job includes building the course image).
- The audit trail recorded `eval_gate` and `eval_deterministic` (both gating) as successful.
- The rubric evaluation step remains advisory (`continue-on-error: true`) and did not pass. It did not block the job: the gating result comes from the deterministic step only.

## Not verified here

- No GitHub Actions run was inspected from this environment, so it is not confirmed that the advisory review has produced a real review in CI.
- Course-image build time on GitHub runners is unmeasured.
- Job timeouts are design decisions in this document, not yet implemented in `ci.yml`. The only `permissions:` blocks implemented are the job-level ones on `advisory-review` and `audit-trail`.
- The OpenRouter rubric judge has not produced a passing result on GitHub Actions: in run #10 the advisory rubric step did not pass (see "Evaluation Harness in run #10" above), so no CI rubric score has been confirmed. The OpenRouter model slug is unverified.
- The reviewer subagent run is unverified: the Claude CLI could not be executed in the development container, so the `claude -p --agent marketradar-code-reviewer` invocation, the `--agent` CLI behaviour and the subagent's JSON output have only been exercised through a fake `subprocess.run` in `eval/test_policy.py`.
- MCP retrieval in CI is unverified: it is not confirmed that the retrieval server starts under `--strict-mcp-config` or that the subagent calls it.
- PR comment posting via `gh pr comment` is unverified.
- The presence of the `ANTHROPIC_API_KEY` repository secret is unverified.
- The `audit-trail` PR comment ("Post audit summary comment") has not been observed in GitHub Actions. Fork PRs get a read-only `GITHUB_TOKEN`, so on fork PRs that step is expected to fail without affecting the artifact upload.
