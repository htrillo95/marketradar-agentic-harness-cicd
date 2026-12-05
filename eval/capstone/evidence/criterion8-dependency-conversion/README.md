# Criterion 8 measurement: dependency-audit conversion (ADR-003)

A before-and-after measurement of the dependency-audit report step converted in ADR-003. The original agent is compared with the deterministic script on the same npm data.

- **Measured:** 2026-12-01, 02:58–03:16 UTC.
- **Measured in:** the development container, from `/workspace`, at `HEAD` `f3d3d5e`.
- **Copied from:** `/tmp/criterion8-measurement/20261201T025818Z/`, unchanged and verified byte for byte.
- **Not yet reflected** in ADR-003, the calibration log or other documentation.

## Baseline: reconstructed, not historical

No historical pre-conversion baseline exists. The `dependency-auditor` agent was never run with a preserved transcript before the conversion (ADR-003, Evidence). The agent sessions here are a **present-day reconstruction** of the pre-conversion approach, measured on 2026-12-01.

- **Agent definition:** `.claude/agents/dependency-auditor.md` v0.2.0, used unchanged. It differs from the pre-conversion v0.1.0 (`30ee3e1`) only in its version and one added paragraph that tells the agent not to run or mention the script. Tools, commands and output specification are unchanged.
- **Model:** `claude-sonnet-5-5`, pinned with `--model`. The definition says `model: inherit`, and the model used before the conversion is unknown.
- **Launch:** `claude -p` with `--agent dependency-auditor`, permission mode `dontAsk`, tools Read, Grep and Glob, plus Bash for exactly the four approved npm commands, and no MCP servers. The existing Bash hook (`scripts/enforce_bash_scope.py`) was active, and its log is in `agent-N/bash-audit-log.jsonl`. Each `agent-N/command.txt` has the exact command.
- **Default Claude Code limits were kept.** Both `npm audit` results were truncated in the middle in every session. That is recorded as observed behaviour, not corrected.
- **Not the original launcher:** Docker isn't available in the development container, so the read-only container launcher `scripts/run-agent.sh` was not used.

## Contents

| Path | What it is |
|---|---|
| `npm-before/` | Wrapper capture before the agent sessions (`bash scripts/run-dependency-audit.sh`): the four npm JSON outputs, npm stderr, and the wrapper's own report. Record: `capture-record.txt`, `wrapper.stdout`, `wrapper.stderr`. |
| `npm-after/` | The same capture after the agent sessions. Record: `capture-record-after.txt`, `wrapper-after.*`. |
| `npm-before.sha256`, `npm-after.sha256` | SHA-256 of the four npm JSON outputs only |
| `agent-1/` … `agent-3/` | Three agent sessions: `transcript.jsonl` (full stream-json), `final-report.md`, `bash-audit-log.jsonl`, `stderr.txt`, `timing.txt` (start, end, wall clock, exit code), `command.txt`, `toolresult-*.txt` (the npm output as the agent received it), `analysis.json`, `agent-N.sha256` |
| `deterministic-1/` … `deterministic-3/` | Three runs of `scripts/audit_dependencies_deterministic.py` on the `npm-before` inputs and the repository lockfiles: `command.txt`, `timing.txt`, stdout, stderr, `inputs.sha256` (hashed just before each run), both reports, `deterministic-N.sha256` |
| `analysis-all.json` | The combined output of `tooling/analyze_sessions.py` for the three sessions |
| `tooling/` | The scripts used: `run_auditor_session.sh` (sessions 2 and 3; session 1 ran the identical command by hand, as `command.txt` records), `run_deterministic.sh`, `analyze_sessions.py`. They were written for this measurement and are not part of the application. |
| `MANIFEST.sha256` | SHA-256 of every file in this directory except itself |

## Known npm input difference

Three of the four npm outputs are byte-identical in `npm-before` and `npm-after`. `audit-client.json` differs: 18,258 against 18,264 bytes.

- **What matches:** the metadata (counts and severities) and the set of 19 vulnerable packages.
- **What differs:** only npm's dependency-graph `effects` links. `@typescript-eslint/eslint-plugin` is attributed under a different `@typescript-eslint` package.
- **Who saw which version:** session 1's truncated tracker-client result matches the `npm-before` version; sessions 2 and 3 match `npm-after`. The deterministic runs used `npm-before`.
- **Cause:** not established. It looks like order-dependent `npm audit` output.

## Latency: script-only against end-to-end

- **Agent:** `timing.txt` gives each session's wall clock. That covers npm collection plus the report together; the two can't be separated within one session.
- **Deterministic, script only:** `deterministic-N/timing.txt` measures the report step alone, on saved inputs, with no npm.
- **Deterministic, end to end:** `capture-record.txt` and `capture-record-after.txt` time the wrapper, which covers npm collection plus the report. There are two samples, and npm's network and cache state dominate them.

Compare the agent's wall clock with the wrapper's end-to-end time, not with the script-only time.

## Integrity notes

- **`agent-1/agent-1.sha256` doesn't cover `agent-1/analysis.json`,** because that file was created afterwards. The manifest was left as it was; `MANIFEST.sha256` covers both.
- **`npm-*.sha256` cover only the four npm JSON outputs,** not the wrapper's reports or stderr.
- **The package-coverage fields in `analysis.json` (`comparison`) are automated text matching and contain known errors:**
  - session 1: `minimatch` is counted because it appears only in the agent's guess about truncated entries;
  - session 2: a grouped `@typescript-eslint/*` row is missed;
  - session 3: no rows are found, because its headings use a different level.

  The manual check made during the measurement found these vulnerable packages listed per session:

  | Session | tracker-api | tracker-client |
  |---|---|---|
  | 1 | 8 of 12 | 12 of 19 |
  | 2 | 9 of 12 | 12 of 19 |
  | 3 | 9 of 12 | 12 of 19 |

  Every session's outdated table lists 8 and 15 packages, while every summary says 14 for tracker-client. The `analysis.json` fields for timing, tokens, cost, tool calls, hook events, truncation and input matching aren't affected.
- **The deterministic reports embed absolute `/tmp/criterion8-measurement/...` input paths,** so they are byte-identical only for the same inputs at the same paths.
- **The session transcripts' `init` events record local Claude Code environment details** (installed plugins and skills, a synced-plugin path containing identifiers, the memory path, the session ID). The same kind of data is in the earlier preserved run transcripts. No credentials were found.
