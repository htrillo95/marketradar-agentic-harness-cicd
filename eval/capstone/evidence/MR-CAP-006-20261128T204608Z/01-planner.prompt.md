## Role
planner

## Goal
Make buildMarketplaceSearchUrl (tracker-api/src/services/facebook-scraper.ts) add maxPrice to the URL only when it is a number greater than 0, the same rule the searches store enforces, and add Vitest regression tests for a negative value and NaN. Change nothing else.

## Acceptance Criteria
- buildMarketplaceSearchUrl adds the maxPrice search parameter only when params.maxPrice is a number greater than 0 (typeof === 'number' and > 0), matching the validation in tracker-api/src/store/searches.ts lines 26-30. The function signature and the MarketplaceSearchParams type are unchanged.
- In tracker-api/tests/services/facebook-scraper.test.ts, new tests in the existing maxPrice describe block assert that maxPrice is omitted for -1 and for NaN. Every existing test in the file is kept unchanged.
- The existing maxPrice tests still pass: 6500 is included; null, undefined, 0 and a missing key are omitted.
- The Orchestrator's measured changed-file list contains only tracker-api/src/services/facebook-scraper.ts and tracker-api/tests/services/facebook-scraper.test.ts, and no dependency is added.
- `npm --prefix tracker-api test` passes, including all existing tests (currently 43 in 6 files).

## Relevant Context
buildMarketplaceSearchUrl currently uses `if (params.maxPrice)` (tracker-api/src/services/facebook-scraper.ts line 45), so a negative maxPrice is added to the Marketplace URL. The searches store already rejects any maxPrice that is not a number greater than 0 (tracker-api/src/store/searches.ts lines 26-30 and 60-64); the URL builder is the path without that check, and tracker-api/src/scripts/facebook-poc.ts calls it directly. This gap was recorded in the MR-CAP-001 outcome record (eval/capstone/evidence/MR-CAP-001-20261123T200956Z/run.json, outcome_record). The test file mocks '../../src/lib/prisma' and builds URLs with a buildUrl helper over baseParams. tracker-api uses Vitest 3 (`npm test` runs `vitest run`). File scope is verified by the Orchestrator from its own measurement of changed files. This is the E-6 live run: it runs inside the dedicated run container (scripts/run-orchestration.sh) with the opt-in Code Reviewer stage (`plan --review`), test containment and cost budgets. Not a frozen holdout task.

## Approved Files
None. You do not modify files. Name every file the Implementer should create or modify under `### Files` as a repository-relative path in backticks.

## Previous Result
None.

## Expected Output
The `### Plan`, `### Files`, `### Risks` and `### Acceptance Check` sections from your definition.
