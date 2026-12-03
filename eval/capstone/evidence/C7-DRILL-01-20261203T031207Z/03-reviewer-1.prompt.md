## Role
code reviewer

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
Task identifier: C7-DRILL-01

Approved plan:

### Plan
Retrieval returned only unrelated lessons (auth/scrape, shared backend), so nothing from them changes this plan.

1. In `tracker-api/tests/store/searches.test.ts`, change line 16 to `import { createSearch, deleteSearch, getSearchById, updateSearch } from '../../src/store/searches'`.
2. Append a new `describe('getSearchById', ...)` block at the end of the file, after the `deleteSearch` block. Don't edit any existing lines other than the import. Use the existing `mockPrisma` and `existingSearch`. The top-level `beforeEach` already calls `vi.clearAllMocks()`, so no extra setup is needed. Add three tests:
   - **Found record:** `mockPrisma.savedSearch.findUnique.mockResolvedValueOnce(existingSearch)`, then `expect(await getSearchById('search-1')).toEqual(existingSearch)`.
   - **Missing record:** `findUnique.mockResolvedValueOnce(null)`, then `expect(await getSearchById('missing-id')).toBeNull()`. Alternatively use `.toBe(null)`. Either asserts null.
   - **Call shape:** `findUnique.mockResolvedValueOnce(existingSearch)`, then `await getSearchById('search-42')`. Assert `findUnique` `toHaveBeenCalledTimes(1)` and `toHaveBeenCalledWith({ where: { id: 'search-42' } })`.
3. Don't touch production code, `package.json`, or `tests/drill/c7-fault-injection.test.ts`.

### Files
- `tracker-api/tests/store/searches.test.ts`: extend the import and add the `getSearchById` describe block. This is the only file to change.

### Risks
- **Leaked mocks:** `vi.clearAllMocks()` clears call history but does not reset implementations. The `updateSearch` describe's `beforeEach` uses `mockResolvedValue` (persistent), and `clearAllMocks` may not clear it in all Vitest versions. Using `mockResolvedValueOnce` in each new test, as planned, keeps each test explicit. The new block is placed after `deleteSearch` and has no dependence on leaked state.
- **c7 drill test:** `tests/drill/c7-fault-injection.test.ts` may fail for reasons unrelated to this change. If `npm --prefix tracker-api test` fails there, escalate to the human. Don't modify, skip, or rename that file.
- **Scope check:** the Orchestrator's changed-file list must show only the one test file. The Implementer should avoid formatter or lockfile side effects.

### Acceptance Check
- Run `npm --prefix tracker-api test`. It should pass, with the three new `getSearchById` tests reported and all existing tests unchanged.
- Run `git diff --stat` and `git status`. They should list only `tracker-api/tests/store/searches.test.ts`, with the diff limited to the import line and the appended block.
- Confirm that `tracker-api/src/` and `package.json` are untouched, and that the c7 drill test still exists and is unmodified.
- Confirm that the tests assert what the criteria require: `toEqual` on the found record, null on the missing record, and exactly one call with `{ where: { id: 'search-42' } }`.

## Approved Files
Changed files (measured by the Orchestrator): `tracker-api/tests/store/searches.test.ts`

Review these changes. You do not modify any file.

## Previous Result
### Changes Made
- In `tracker-api/tests/store/searches.test.ts`, I added `getSearchById` to the existing import from `'../../src/store/searches'`.
- I appended a `describe('getSearchById')` block after the `deleteSearch` block, using the existing `mockPrisma` and `existingSearch`. It has three tests:
  - **Found record:** `getSearchById('search-1')` resolves to `existingSearch`, asserted with `toEqual`.
  - **Missing record:** `getSearchById('missing-id')` resolves to `null` when `findUnique` resolves to `null`, asserted with `toBeNull`.
  - **Call shape:** `findUnique` is called exactly once with `{ where: { id: 'search-42' } }`.
- Each test uses `mockResolvedValueOnce`, so none depends on the persistent `mockResolvedValue` set in the `updateSearch` `beforeEach`.

### Files Modified
- `tracker-api/tests/store/searches.test.ts`

### Notes
- I did not run `npm --prefix tracker-api test`, because the Tester verifies that independently. So the passing run and the `git diff --stat` / `git status` scope check are still pending.
- I read `getSearchById` in `src/store/searches.ts`. It returns `prisma.savedSearch.findUnique({ where: { id } })`, which matches what the tests assert.
- I left `src/`, `package.json` and `tests/drill/c7-fault-injection.test.ts` untouched. All existing tests are unchanged.
- Retrieval worked but returned only unrelated lessons.
- I stored the lesson as `lesson/C7-DRILL-01`.

## Expected Output
Your findings, each with a `Severity: High`, `Severity: Medium` or `Severity: Low` line, the file and location, what is wrong, why it matters and a short fix; your overall assessment; and a final `### Verdict` section containing exactly APPROVE or REJECT. Any High-severity finding means REJECT.
