Task identifier: MR-CAP-006

Implementation summary:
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

Code review outcome: APPROVE (Code Reviewer attempt 1; explicit verdict APPROVE; 0 High-severity findings).

Code review report:
## Review: MR-CAP-006 (`buildMarketplaceSearchUrl` maxPrice guard)

I retrieved prior lessons first. They covered scraping feasibility, authentication and empty-scrape diagnostics, and none apply to this change.

I read the source and the tests. I did not run the suite and could not check `git diff --name-only`. That check belongs to the Orchestrator and Tester.

**Confirmed correct**
- **Source change:** `facebook-scraper.ts:45` is now `typeof params.maxPrice === 'number' && params.maxPrice > 0`. The signature, the `MarketplaceSearchParams` type and the `searchParams.set` body are unchanged.
- **New tests:** `facebook-scraper.test.ts:77-82` add an `it.each` for `-1` and `NaN` inside the `maxPrice` describe block. It follows the style of the existing `it.each`. The existing tests at lines 63-75 and 84-88 are untouched.
- **Existing cases:** 6500 is still included. `null`, `undefined`, `0` and a missing key are still omitted.

**Findings**

1. **Severity: Low**
   - **File and location:** `tracker-api/src/services/facebook-scraper.ts:45` and `tracker-api/src/store/searches.ts:26-30`
   - **What is wrong:** The task says the rule matches the store, but they differ for `NaN` and `Infinity`. The store rejects values with `typeof !== 'number' || <= 0`. `NaN <= 0` is false, so the store accepts `NaN`. The scraper now drops `NaN`.
   - **Why it matters:** The scraper is the stricter of the two, which is safe. A `NaN` saved to the store would silently lose its price filter instead of being rejected up front.
   - **Fix:** None needed here, because the task limits the scope. Optionally note the difference, or tighten the store in a separate task.

2. **Severity: Low**
   - **File and location:** `tracker-api/tests/services/facebook-scraper.test.ts:79`
   - **What is wrong:** The `NaN` test passes even without the fix, because `NaN` is already falsy.
   - **Why it matters:** It is only a regression guard, not proof of the fix. The `-1` test is the one that fails without the change, and the Implementer and Planner both acknowledged this.
   - **Fix:** None. The task asked for this test.

**Overall assessment:** The change is minimal and correct, and it meets the acceptance criteria as far as the code shows. I could not confirm the changed-file list, the absence of new dependencies or the 45-test pass. The Tester should check those. I found no High or Medium issues.

### Verdict
APPROVE

Test results (Tester attempt 1, PASS):
### Result
PASS

### Validation Performed
- Ran `npm --prefix tracker-api test` once. It reported 6 test files passed and 45 tests passed, which is the 43 existing tests plus the 2 new ones.
- Used Grep to read `facebook-scraper.ts`. Line 45 is `if (typeof params.maxPrice === 'number' && params.maxPrice > 0)`, followed by the unchanged `searchParams.set('maxPrice', String(params.maxPrice))`. Line 32 still has `maxPrice?: number | null`.
- Used Grep to read the test file's `maxPrice` describe block (lines 62–87):
  - The existing tests for 6500, null/undefined/0 and the missing key are still there.
  - A new `it.each` at lines 77–82 covers `-1` and `NaN`. Each asserts that `searchParams.has('maxPrice')` is `false`.
- Retrieval returned only scraping and authentication lessons, none relevant to this change.

### Findings
- No command was denied.
- I did not check changed files or dependencies myself. I used the Orchestrator's list of two files, `facebook-scraper.ts` and `facebook-scraper.test.ts`. I did not open `searches.ts` lines 26–30. The rule matches the Implementer's description, but I haven't confirmed that against the file.
- The `NaN` test would also pass without the fix, because `NaN` is falsy. It only guards against regressions. The `-1` test is the one that exercises the change.

### Failed Acceptance Criteria
None.

Requested final status: COMPLETE

Record the outcome with key `task-outcome/MR-CAP-006`.