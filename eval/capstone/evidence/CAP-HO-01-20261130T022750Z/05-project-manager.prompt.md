Task identifier: CAP-HO-01

Implementation summary:
### Changes Made
- I added `deleteMany: vi.fn()` to the hoisted `mockPrisma.savedSearch`.
- I extended the import to `{ createSearch, deleteSearch, updateSearch }`.
- I appended a `describe('deleteSearch')` block with three tests:
  - `{ count: 1 }` makes it return `true`.
  - `{ count: 0 }` makes it return `false`.
  - `deleteSearch('search-42')` calls `deleteMany` exactly once, with `{ where: { id: 'search-42' } }`.
- No existing tests were edited.

### Files Modified
- `tracker-api/tests/store/searches.test.ts`

### Notes
- I did not run the test suite, because the role definition says the Implementer must not evaluate its own work with the test runner. The Tester needs to run `npm --prefix tracker-api test`.
- I also did not run the optional `> 0` to `>= 0` mutation check, because it would mean editing the source file.
- I did not run a formatter or `npm install`, and I added no dependencies.
- Retrieval worked but returned only unrelated lessons. I stored the lesson under `lesson/CAP-HO-01`.

Code review outcome: APPROVE (Code Reviewer attempt 1; explicit verdict APPROVE; 0 High-severity findings).

Code review report:
## Review: CAP-HO-01 `deleteSearch` regression tests

Retrieval worked. It returned only unrelated lessons (scrape auth, shared backend), and none apply to this change.

I read the test file and `deleteSearch` in `tracker-api/src/store/searches.ts` (lines 103-109). The function calls `prisma.savedSearch.deleteMany({ where: { id } })` and returns `result.count > 0`.

**Acceptance criteria**
- **Mock and import:** `deleteMany: vi.fn()` is in the hoisted mock (line 8). The import is extended to `{ createSearch, deleteSearch, updateSearch }` from `'../../src/store/searches'` (line 16).
- **Existing tests:** all existing `createSearch` and `updateSearch` tests (lines 47-173) look unchanged.
- **New tests:** the new `describe('deleteSearch')` block (lines 175-198) has three tests.
  - `{ count: 1 }` returns `true`.
  - `{ count: 0 }` returns `false`.
  - A call with `'search-42'` runs `deleteMany` once, with `{ where: { id: 'search-42' } }`.
- **Mock isolation:** each test consumes its own `mockResolvedValueOnce` value. The top-level `beforeEach` runs `vi.clearAllMocks()`, so call counts don't leak between tests.
- **Scope:** the `updateSearch` describe's `beforeEach` (line 107) is scoped to that block, so it doesn't affect the new tests.

**Findings**

No High, Medium or Low issues. The tests match the source's behavior, and the assertions would catch regressions such as a changed `where` shape, `> 0` becoming `>= 0`, or a duplicate call.

**Not verified**
- I did not run `npm --prefix tracker-api test`. The Tester still has to confirm it passes.
- I did not confirm the changed-file list with `git diff`, or that `package.json` and the lockfile are unchanged. The Orchestrator's measured list names only this file.

## Overall assessment
The change is minimal, additive and in scope. It meets every code-level acceptance criterion. Approval depends on the Tester's passing run.

### Verdict
APPROVE

Test results (Tester attempt 1, PASS):
### Result
PASS

### Validation Performed
- Retrieval MCP query ran. It returned only unrelated lessons.
- Read `tracker-api/tests/store/searches.test.ts` and the `deleteSearch` source (`src/store/searches.ts` lines 103-109).
- Ran `npm --prefix tracker-api test` once, exactly as authorized. 6 test files passed and 48 of 48 tests passed. `searches.test.ts` now runs 15 tests: 12 existing and 3 new.

### Findings
- The hoisted mock now includes `deleteMany: vi.fn()` on `savedSearch`.
- The import is `{ createSearch, deleteSearch, updateSearch }` from `'../../src/store/searches'`.
- The new `describe('deleteSearch')` block has three tests:
  - `{ count: 1 }` returns `true`.
  - `{ count: 0 }` returns `false`.
  - `deleteMany` is called exactly once with `{ where: { id: 'search-42' } }`.
- The existing `createSearch` and `updateSearch` tests are unchanged.
- The source implementation (`deleteMany({ where: { id } })`, returning `count > 0`) matches what the tests assert.
- The Orchestrator's changed-file list contains only `tracker-api/tests/store/searches.test.ts`. I did not check file scope myself, as the command rules require. I saw no sign of an added dependency in the test file.
- No commands were denied.

### Failed Acceptance Criteria
None.

Requested final status: COMPLETE

Record the outcome with key `task-outcome/CAP-HO-01`.