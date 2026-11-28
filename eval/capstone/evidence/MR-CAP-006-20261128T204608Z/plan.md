### Plan
1. In `buildMarketplaceSearchUrl`, change line 45 from `if (params.maxPrice)` to `if (typeof params.maxPrice === 'number' && params.maxPrice > 0)`. This is the same rule as `searches.ts` lines 26-30. Leave the signature, the `MarketplaceSearchParams` type and the `searchParams.set` body as they are.
2. In the existing `describe('maxPrice')` block of `tracker-api/tests/services/facebook-scraper.test.ts`, add a new `it.each` with two cases:
   - `{ label: '-1', maxPrice: -1 }`
   - `{ label: 'NaN', maxPrice: NaN }`
   
   Each case asserts `buildUrl({ maxPrice }).searchParams.has('maxPrice')` is `false`, in the same style as the existing `it.each`. Don't touch the existing tests.
3. Run `npm --prefix tracker-api test` and confirm all 43 existing tests plus the 2 new ones pass.

### Files
- `tracker-api/src/services/facebook-scraper.ts`: tighten the maxPrice condition at line 45.
- `tracker-api/tests/services/facebook-scraper.test.ts`: add the -1 and NaN regression tests inside the maxPrice describe block.

### Risks
- **NaN test:** NaN is already falsy, so it passes before the fix. It guards against future regressions and doesn't prove the fix. Only the -1 test fails before the change.
- **Infinity:** `Infinity` is a number greater than 0, so it would still be added to the URL. That matches the stated rule and the store, so don't add extra checks, because they would go beyond scope.
- **Retrieval:** The lessons returned (about scraping and authentication) were not relevant to this change.
- **Unread file:** I did not open `searches.ts`. The rule comes from the task text, so the Implementer should check lines 26-30 against it.
- **File scope:** Make no other edits, such as to `facebook-poc.ts` or `package.json`.

### Acceptance Check
- `git diff --name-only` lists exactly the two files above, and `package.json` and the lockfile are unchanged.
- `npm --prefix tracker-api test` passes with 45 tests in 6 files (43 existing plus 2 new).
- Temporarily reverting line 45 would make the -1 test fail. This is an optional check for the Tester, who must not leave source changes behind.
- Confirm the following in the diff:
  - The 6500 case still includes `maxPrice`.
  - The null, undefined, 0 and missing-key cases still omit it.
  - The signature and type are unchanged.