## Role
tester

## Goal
Make buildMarketplaceSearchUrl (tracker-api/src/services/facebook-scraper.ts) add maxPrice to the URL only when it is a number greater than 0, the same rule the searches store enforces, and add Vitest regression tests for a negative value and NaN. Change nothing else.

## Acceptance Criteria
- buildMarketplaceSearchUrl adds the maxPrice search parameter only when params.maxPrice is a number greater than 0 (typeof === 'number' and > 0), matching the validation in tracker-api/src/store/searches.ts lines 26-30. The function signature and the MarketplaceSearchParams type are unchanged.
- In tracker-api/tests/services/facebook-scraper.test.ts, new tests in the existing maxPrice describe block assert that maxPrice is omitted for -1 and for NaN. Every existing test in the file is kept unchanged.
- The existing maxPrice tests still pass: 6500 is included; null, undefined, 0 and a missing key are omitted.
- The Orchestrator's measured changed-file list contains only tracker-api/src/services/facebook-scraper.ts and tracker-api/tests/services/facebook-scraper.test.ts, and no dependency is added.
- `npm --prefix tracker-api test` passes, including all existing tests (currently 43 in 6 files).

## Relevant Context
Command rules for this session (governance D18):
1. Use the Bash tool only to run the tests, with exactly `npm --prefix tracker-api test`, character for character, or with the run-tests skill, which runs the same command. Run it once.
2. Do not add anything to it: no pipes (`|`, for example `| tail`), no redirects (`>`, `2>&1`), no shell operators (`&&`, `;`, `||`, `&`), no `cd`, and no extra arguments or flags.
3. Do not use Bash for anything else, including repository inspection: no `git`, `ls`, `cat`, `find`, `head`, `grep` or similar commands. For any inspection you need, use only the read-only Read, Grep and Glob tools.
4. Do not verify file changes or repository scope yourself. The Orchestrator performs file-scope verification: it measures which files changed and enforces the approved file list. Rely on the changed-file list it gives you.
5. Do not shorten the output. The tool response returns the complete Vitest output, including the `Test Files` and `Tests` summary lines. Read the results from that response.
6. Any other command is denied before it runs and escalates this run to a human, even if the tests pass. Never retry a denied command, in its original or any modified form, and never treat a denial as permission to run a different command.
7. A denial does not withdraw the authorized test command. If you have not run it yet, run `npm --prefix tracker-api test` exactly once, as in rule 1, so your report contains real test results. The run is still escalated.
8. Report every denial accurately: name the denied command and quote the error verbatim under `### Findings`. If the authorized command itself is denied, errors or cannot run, do not work around it: report FAIL, quote the error and stop.

## Approved Files
Changed files (measured by the Orchestrator): `tracker-api/src/services/facebook-scraper.ts`, `tracker-api/tests/services/facebook-scraper.test.ts`

## Previous Result
### Changes Made
- In `buildMarketplaceSearchUrl`, the condition on line 45 changed from `if (params.maxPrice)` to `if (typeof params.maxPrice === 'number' && params.maxPrice > 0)`. This matches `searches.ts` lines 25-31, which reject a value unless it is a number greater than 0. The signature, the `MarketplaceSearchParams` type and the `searchParams.set` body are unchanged.
- In the `maxPrice` describe block, I added an `it.each` with two cases, `-1` and `NaN`. Each asserts that `searchParams.has('maxPrice')` is `false`, in the same style as the existing `it.each`. No existing test was touched.

### Files Modified
- `tracker-api/src/services/facebook-scraper.ts`
- `tracker-api/tests/services/facebook-scraper.test.ts`

### Notes
- I did not run the test suite, because the role rules say not to evaluate my own work with the test runner. The Tester should run `npm --prefix tracker-api test` and expect 45 tests in 6 files.
- NaN is already falsy, so that test passes before the fix too and only guards against regressions. The `-1` test is the one that fails without the change.
- `Infinity` still gets added to the URL, which matches the store's rule. I added no extra check.
- I read `searches.ts` and confirmed the rule against lines 25-31.
- Retrieval returned only lessons about scraping and authentication, which were not relevant here.
- I stored the lesson under `lesson/MR-CAP-006`.
- No other files were edited and no dependency was added.

## Expected Output
The `### Result` (PASS or FAIL), `### Validation Performed`, `### Findings` and `### Failed Acceptance Criteria` sections from your definition.
