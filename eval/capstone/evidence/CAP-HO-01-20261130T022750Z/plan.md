### Plan
Retrieval returned only unrelated lessons (scrape auth, shared backend), so nothing from them changes this plan.

1. In the hoisted `mockPrisma.savedSearch` (lines 4-8), add `deleteMany: vi.fn(),`. Leave the other mocks as they are.
2. Change the import on line 15 to `import { createSearch, deleteSearch, updateSearch } from '../../src/store/searches'`.
3. Append a new `describe('deleteSearch', ...)` block at the end of the file. Don't edit any existing test. The top-level `beforeEach` already calls `vi.clearAllMocks()`. The block has three tests:
   - **Match:** `deleteMany.mockResolvedValueOnce({ count: 1 })`. Expect `await deleteSearch('search-1')` to be `true`.
   - **No match:** `deleteMany.mockResolvedValueOnce({ count: 0 })`. Expect `await deleteSearch('missing-id')` to be `false`.
   - **Call shape:** resolve `{ count: 1 }`, then call `deleteSearch('search-42')`. Expect `deleteMany` to have been called exactly once (`toHaveBeenCalledTimes(1)`) and with `{ where: { id: 'search-42' } }` (`toHaveBeenCalledWith`).

### Files
- `tracker-api/tests/store/searches.test.ts`: add the `deleteMany` mock, extend the import, and add the `deleteSearch` describe block. This is the only file to change.

### Risks
- **Existing tests:** adding `deleteMany` to the mock object and extending the import shouldn't affect them. Don't reformat or reorder anything else, so the diff stays additive.
- **Scope:** don't run formatters or `npm install`. They could touch other files or the lockfile, which would break the file-scope and no-dependency criteria.
- **Mock reset:** `vi.clearAllMocks()` clears call history, but `mockResolvedValueOnce` values queued and never consumed can leak. Each test above consumes its own value, so this is fine.

### Acceptance Check
- `git diff --name-only` lists only `tracker-api/tests/store/searches.test.ts`, and `package.json` and the lockfile are unchanged.
- The diff shows only added lines, apart from the one modified import line.
- `npm --prefix tracker-api test` passes, with the three new `deleteSearch` tests and every existing test green.
- Optional mutation check: temporarily changing `> 0` to `>= 0` in the source should make the `count: 0` test fail. Revert it afterwards, and don't leave it in the changed-file list.