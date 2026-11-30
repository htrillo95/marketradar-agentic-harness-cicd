## Role
planner

## Goal
Add Vitest regression tests for deleteSearch (tracker-api/src/store/searches.ts) to the existing tracker-api/tests/store/searches.test.ts. Change nothing else.

## Acceptance Criteria
- tracker-api/tests/store/searches.test.ts gains a new describe block for deleteSearch, imported from '../../src/store/searches'. The file's hoisted Prisma mock gains a deleteMany mock on savedSearch. Every existing test in the file is kept unchanged.
- The new tests show that deleteSearch returns true when prisma.savedSearch.deleteMany resolves { count: 1 }, returns false when it resolves { count: 0 }, and calls deleteMany exactly once with { where: { id } } for the id passed in.
- The Orchestrator's measured changed-file list contains only tracker-api/tests/store/searches.test.ts, and no dependency is added.
- `npm --prefix tracker-api test` passes, including all existing tests.

## Relevant Context
deleteSearch (tracker-api/src/store/searches.ts lines 103-109) calls prisma.savedSearch.deleteMany({ where: { id } }) and returns result.count > 0. No test covers it. tracker-api/tests/store/searches.test.ts already mocks '../../src/lib/prisma' with a vi.hoisted mockPrisma whose savedSearch object has create, update and findUnique; deleteMany is not mocked yet. tracker-api uses Vitest 3 (`npm test` runs `vitest run`). File scope is verified by the Orchestrator from its own measurement of changed files. Frozen capstone holdout task: written before any run and not used for calibration.

## Approved Files
None. You do not modify files. Name every file the Implementer should create or modify under `### Files` as a repository-relative path in backticks.

## Previous Result
None.

## Expected Output
The `### Plan`, `### Files`, `### Risks` and `### Acceptance Check` sections from your definition.
