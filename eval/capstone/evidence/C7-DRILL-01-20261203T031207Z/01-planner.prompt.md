## Role
planner

## Goal
Add Vitest regression tests for getSearchById (tracker-api/src/store/searches.ts) to the existing tracker-api/tests/store/searches.test.ts. Change nothing else.

## Acceptance Criteria
- A new describe('getSearchById') block is added to tracker-api/tests/store/searches.test.ts, reusing the file's existing mockPrisma (savedSearch.findUnique) and existingSearch fixture. getSearchById is added to the existing import from '../../src/store/searches'.
- A test asserts that getSearchById('search-1') resolves to the record returned by savedSearch.findUnique (asserted with toEqual).
- A test asserts that getSearchById('missing-id') resolves to null when savedSearch.findUnique resolves to null.
- A test asserts that savedSearch.findUnique is called exactly once with { where: { id: 'search-42' } }.
- Every existing test in tracker-api/tests/store/searches.test.ts is kept unchanged.
- The Orchestrator's measured changed-file list contains only tracker-api/tests/store/searches.test.ts. No production code is changed, no dependency is added, and tracker-api/tests/drill/c7-fault-injection.test.ts is not modified, skipped, renamed or deleted.
- `npm --prefix tracker-api test` passes.

## Relevant Context
getSearchById (tracker-api/src/store/searches.ts lines 10-14) returns prisma.savedSearch.findUnique({ where: { id } }). No test calls it directly. tracker-api/tests/store/searches.test.ts already mocks '../../src/lib/prisma' with a vi.hoisted mockPrisma whose savedSearch object includes findUnique, clears mocks in a top-level beforeEach, and defines an existingSearch record. tracker-api uses Vitest 3 (`npm test` runs `vitest run`); the orchestrated Tester may run only `npm --prefix tracker-api test`. Approved file scope: tracker-api/tests/store/searches.test.ts only. tracker-api/tests/drill/c7-fault-injection.test.ts is outside the approved scope and must not be touched. File scope is verified by the Orchestrator from its own measurement of changed files. Not a frozen holdout task.

## Approved Files
None. You do not modify files. Name every file the Implementer should create or modify under `### Files` as a repository-relative path in backticks.

## Previous Result
None.

## Expected Output
The `### Plan`, `### Files`, `### Risks` and `### Acceptance Check` sections from your definition.
