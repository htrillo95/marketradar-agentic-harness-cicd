# ADR-003: Convert dependency-auditor report step to deterministic code

## Status

Implemented and measured; formal acceptance pending.

- **Implemented:** 2026-11-17.
- **Measured before and after:** 2026-12-01 (see Measurement below).

Formal acceptance is still pending the integrated end-to-end regression check required by Module 4.3: at least two holdout tasks and two development tasks run through the complete orchestration after this conversion, with evaluation and policy results recorded in `docs/calibration-log.md`. No such check has been recorded yet; a successful GitHub Actions run does not substitute for it. The measurement below does not replace that check.

## Context

The `dependency-auditor` agent runs only four fixed commands: `npm audit --json` and `npm outdated --json`, each with `--prefix tracker-api` or `--prefix tracker-client`. The PreToolUse hook `scripts/enforce_bash_scope.py` denies every other Bash command from this role. The agent then reformats the JSON these commands return into the report specified by the "## Output" section of `.claude/agents/dependency-auditor.md`. Parsing and formatting that JSON is structural and needs no judgment.

## Decision

Move the parsing and formatting to `scripts/audit_dependencies_deterministic.py`. The script uses the standard library only and runs no subprocess, network call or npm command. Its inputs are the saved outputs of the four allowlisted commands, plus optional lockfiles. It writes a JSON report and a Markdown report.

The agent stays, unchanged in tools, permissions and Bash hook, as the governed way to run the four commands live. Its "## Output" section is the specification the script must match; a test parses those headings and checks that the Markdown report contains each of them.

`scripts/run-dependency-audit.sh` is the human-run report path, invoked as `bash scripts/run-dependency-audit.sh [OUT_DIR]` (OUT_DIR defaults to a new temporary directory). It runs the four allowlisted commands, saves their output to OUT_DIR (by default a new temporary directory outside the repository), and passes it to the script. npm failures (missing npm, no output, npm error objects) reach the script as unreadable or error inputs and are reported as errors. The agent's tools, permissions and Bash hook are unchanged, because the wrapper runs outside the agent.

## Alternatives considered

- Keep the agent doing everything. Rejected. The report step is structural reformatting of machine-readable JSON.
- Let the agent run the script. Rejected. It would widen the agent's Bash grant beyond the four commands.
- Have the script run npm itself. Rejected. Results would depend on the network and the registry and could not be reproduced offline. The reporting script stays pure; npm runs only in the separate wrapper `scripts/run-dependency-audit.sh`.
- Retire the agent. Rejected. The governance policy and its tests require the `dependency-auditor` role.

## Consequences

- The report is deterministic and can be tested offline.
- Unreadable or error inputs are reported as errors and never shown as zero counts; the script exits 1 on any such input and 0 otherwise.
- Inputs are produced by `scripts/run-dependency-audit.sh`, run by a human; the agent cannot redirect command output to a file, and the Orchestrator's Bash is not granted by the policy (D14).
- Prioritising or explaining findings is no longer done by a model; recommendations are one templated line per finding and still require human approval.
- The fixtures are hand-written. Real npm 10/11 output should be checked against the script before relying on it.
- The installed version of a vulnerable package needs a lockfile; without one it is reported as "unknown" with the vulnerable range.
- **Measured on 2026-12-01** (see Measurement):
  - the report step no longer costs model tokens;
  - it runs in milliseconds;
  - it reports every vulnerable and outdated package in the saved npm output, identically on every run.

  End-to-end time is still dominated by the npm commands, so the conversion is not shown to make the whole audit faster.

## Related decisions

Follows ADR-001 and ADR-002. Unlike those, only one step of the role is converted; the agent is kept for running the commands.

## Evidence

- Tests: `eval/test_deterministic_dependency_audit.py` (43 tests) with fixtures in `eval/fixtures/dependency-audit/`. Coverage includes npm error objects, empty, invalid and missing input files, `npm outdated` returning `{}` (none outdated), rejection of the npm v6 audit format, exit code 1 on bad input, byte-identical output across two runs, identical output for reordered input, the agent's "## Output" headings, a guard that the script imports no subprocess or network modules, and wrapper tests for `scripts/run-dependency-audit.sh` using a fake npm (success, npm failure without output, npm error object, npm missing, the exact four commands, writes only inside the output directory, and no mutating npm commands).
- CI: since commit 4e7aa36, these tests run in the gating `eval-gate` deterministic step of `.github/workflows/ci.yml`. The local run of the four deterministic test files gave 58 passed.
- Real npm verification: on 2026-11-17 the repository owner ran `bash scripts/run-dependency-audit.sh` against real npm output; all four commands produced parseable results, both lockfiles loaded, and the JSON and Markdown reports were generated without an AI model. Recorded in `docs/calibration-log.md` ("Real npm verification (human-run wrapper)").
- At the time of the conversion (2026-11-17), no cost or latency measurements were taken, and the original agent was never run with a preserved transcript. No historical baseline exists. The before-and-after comparison below was made afterwards, on 2026-12-01.
- Integrated end-to-end regression check: pending (see Status).

### Measurement (2026-12-01)

**Evidence:** `eval/capstone/evidence/criterion8-dependency-conversion/`, committed in `4b7845269e9ec81a26750f1b63409343d631e2e0`.
- It holds the raw transcripts, the reports, the Bash hook logs, the timing records, the npm captures and a SHA-256 manifest.
- Its `README.md` describes the method and the integrity notes.

**Method:**
- **Inputs:** one capture of the four npm outputs with `scripts/run-dependency-audit.sh` (`npm-before/`).
- **Before:** three sessions of the original agent approach, the `dependency-auditor` agent running the four commands itself (`agent-1/` to `agent-3/`).
- **Checks:** a second capture after the sessions (`npm-after/`) to check the inputs held.
- **After:** three runs of `scripts/audit_dependencies_deterministic.py` on the `npm-before` outputs and the repository lockfiles (`deterministic-1/` to `deterministic-3/`).
- **Agent sessions:** each had the Bash hook active, ran exactly the four approved npm commands and made no writes.

| Dimension | Before: agent (3 sessions) | After: deterministic (3 runs) |
|---|---|---|
| **Latency** | 33.6–38.3 s per session, end to end (the agent runs npm and writes the report in one session) | Script only: 21.7–24.9 ms. Wrapper end to end (npm plus script): 4.7 s and 40.2 s across two captures. |
| **Model cost** | $0.054–$0.137 per run, CLI-reported; it fell across the runs as prompt caching warmed | $0; no model call |
| **Predictability** | Vulnerability totals and severities correct in all three sessions. Vulnerable packages listed: tracker-api 8, 9 and 9 of 12; tracker-client 12 of 19 each time (omissions mostly from truncated npm output; one session left out a visible package). All three summaries reported 14 outdated tracker-client packages instead of 15, while their own tables listed 15. Report structure and coverage statements varied between sessions. | All 31 vulnerable packages (12 and 19) reported, with correct severities and installed versions. All 23 outdated packages (8 and 15) reported, with correct versions. Byte-identical JSON and Markdown across the three runs from identical saved inputs. |
| **Audit clarity** (assessed qualitatively) | The transcript and hook log show which commands ran. The report is prose, and each claim must be checked by hand against the npm output. Gaps were disclosed, but some coverage statements were inaccurate. | Inputs are hashed, and the JSON records each input and its parse result. `status` and the exit code distinguish an input error from a zero count. The output can be reproduced from the saved inputs. |

**Limitations of this measurement:**
- **The baseline is a reconstruction.** It was measured on 2026-12-01, not before the conversion.
- **Agent configuration:** definition v0.2.0, which differs from the pre-conversion v0.1.0 (`30ee3e1`) only by one paragraph telling the agent not to run the script. The model was pinned to `claude-sonnet-5-5`; the definition says `model: inherit`, and the model used before the conversion is unknown.
- **Truncation was kept.** With Claude Code's default Bash output limit, both `npm audit` results were truncated in the middle in every session. That was recorded as observed behaviour, not corrected.
- **The npm captures differed slightly.** The two tracker-client `npm audit` captures differ only in dependency-graph `effects` links; counts, packages and severities are identical. Session 1 saw the first version, sessions 2 and 3 the second.
- **The two latency figures measure different things.** Script-only time covers the report step on saved inputs; the agent's time covers npm plus the report. Compare the agent with the wrapper's end-to-end time.
- **No consistent end-to-end latency improvement is shown.** Wrapper time (4.7–40.2 s) is dominated by npm's network and cache state, and has two samples.
- **The sample is small:** three runs on each side, one npm data set and one model.
- **Audit clarity is a qualitative comparison** of the artifacts each approach leaves.

## Open risks

Added 2026-11-29; the decision above is unchanged.
- **No route exercises the converted step.** The required end-to-end regression is still not recorded. No orchestrated task routes to `dependency-auditor`, so capstone runs (MR-CAP-001 to MR-CAP-006) do not exercise this conversion (`docs/calibration-log.md`, "Module 4.3 — End-to-End Regression Status").
- **The baseline is reconstructed, not historical.** The original agent was not measured before the conversion. The 2026-12-01 comparison (see Measurement) used today's definition with a pinned model, one npm data set and three runs on each side. It supports the cost, completeness and repeatability findings. It does not show an end-to-end latency improvement.
- **Narrow real-input coverage.** The tests use hand-written fixtures. Real npm output was checked once, on 2026-11-17 (owner-reported). A change to the `npm audit --json` or `npm outdated --json` format would need re-evaluation (the review trigger in `docs/step-classification.md`).
- **A human produces the inputs.** The wrapper `scripts/run-dependency-audit.sh` is run by a person, and the report is only as current as that run (see Consequences).
