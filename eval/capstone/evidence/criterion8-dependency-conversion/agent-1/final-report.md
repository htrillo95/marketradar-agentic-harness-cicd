### Summary

| Manifest | Vulnerable packages | Severity breakdown | Outdated packages |
|---|---|---|---|
| `tracker-api` | 12 | 3 critical, 7 high, 2 moderate | 8 |
| `tracker-client` | 19 | 0 critical, 9 high, 10 moderate | 14 |

**Limitation:** the tool output was truncated in the middle for both audit commands. About 4,000 characters were lost for `tracker-api` and about 8,000 for `tracker-client`. The vulnerability tables below list only the entries I could see. The totals come from each audit's `metadata` block and are complete. The outdated lists are complete.

### Vulnerabilities

**tracker-api** (8 of 12 entries visible)

| Package | Installed | Severity | Advisory | Fixed version |
|---|---|---|---|---|
| vitest (direct) | 3.2.x (3.2.7 per `npm outdated`) | critical | GHSA-82fw-gwwq-j7x9: path traversal / arbitrary file read via the `@vitest/mocker` redirect mock. Also pulls in the `tinypool` and `@vitest/mocker` findings. | 5.1.2 (semver-major) |
| tinypool | not shown | critical | GHSA-85c8-ppgw-ccpr: prototype pollution gadget to RCE in `run()` options. Another advisory is partly truncated: prototype pollution, CWE-1321, `<=2.1.0`, GHSA ID cut off (`...5gmw-xhrv-c9v3`). | Fixed in tinypool 2.1.2 or later. Resolved via the vitest upgrade. |
| @vitest/mocker | not shown | moderate | GHSA-82fw-gwwq-j7x9 (path traversal) and GHSA-qxg6-89mg-rqv8 (code injection via unauthenticated manual mock registration) | 4.1.12 or later, via vitest 5.1.2 (major) |
| body-parser | 2.0.0–2.3.0 | high | GHSA-27r3-jxmh-p828: DoS via trailing bytes after a compressed request body (CVSS 7.5) | 2.4.0 or later. `fixAvailable: true`, non-major. |
| prisma (direct) | 6.19.3 | high | Transitive, through `@prisma/config` | 7.10.1 (semver-major) |
| @prisma/config | not shown | high | Transitive, through `deepmerge-ts` and `effect` | via prisma 7.10.1 (major) |
| deepmerge-ts | not shown | high | GHSA-ggr8-5vv4-36mx: stack exhaustion on recursive object graphs | 8.0.0 or later, via prisma 7.10.1 (major) |
| effect | not shown | high | GHSA-7589-6fvf-x4pw: ReDoS in the `Schema.TemplateLiteral` regex | later than 3.22.0, via prisma 7.10.1 (major) |

Of the 12 entries, 4 were truncated and not visible. The metadata shows 3 critical, and I can only identify two of them (vitest, tinypool). Rerunning the command would be needed to see the rest.

**tracker-client** (about 14 of 19 entries visible)

| Package | Installed | Severity | Advisory | Fixed version |
|---|---|---|---|---|
| vite (direct) | 8.1.4 | high | Five advisories, affected range 8.0.0–8.1.5: GHSA-587h-7wmj-h5pm (high), GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw and GHSA-rq7h-c2jc-7f22 (moderate), GHSA-9jrq-w75r-8gcw (low) | later than 8.1.5. `fixAvailable: true`, non-major. |
| zod | not shown | high | GHSA-mrhx-c7xc-m3w5: memory exhaustion on oversized constrained collections (CVSS 7.5) | 4.6.6 or later. `fixAvailable: true`. |
| source-map-js | 1.0.0–1.2.1 | high | GHSA-68fv-2mgg-jv7q: event-loop DoS via source-map section offsets (CVSS 7.5) | 1.2.2 or later. `fixAvailable: true`. |
| brace-expansion | not shown | high | GHSA-mh99-v99m-4gvg and GHSA-rgw5-rvv9-x895 (DoS, CVSS 7.5), plus one more truncated advisory about quadratic-time expansion (GHSA-ID cut off) | 5.0.9 or later at minimum (stated ranges `<5.0.8` and `<5.0.9`; the third advisory's range was truncated). `fixAvailable: true`. |
| baseline-browser-mapping | not shown | moderate | GHSA-w5vr-8v7q-w6rv: process termination on invalid input (DoS) | 2.11.0 or later. `fixAvailable: true`. |
| typescript-eslint (direct) | 8.63.0 | moderate | Transitive, through the `@typescript-eslint/*` packages (range ≤8.72.2). These get `typescript-estree` from `minimatch`. | `fixAvailable: true`. `npm outdated` shows 8.74.0 as the latest. |
| @typescript-eslint/eslint-plugin, parser, type-utils, typescript-estree, utils | not shown | moderate | Transitive, through `minimatch` | via typescript-eslint |
| @eslint/config-array | not shown | moderate | Transitive, through `minimatch` | `fixAvailable: true` |

About 5 entries were truncated and not visible. They probably include `minimatch` and other transitive packages, but I haven't confirmed that.

### Outdated dependencies

**tracker-api**

| Package | Current | Wanted | Latest |
|---|---|---|---|
| @prisma/client | 6.19.3 | 6.19.3 | 7.10.1 |
| @types/node | 24.13.3 | 24.19.4 | 26.6.11 |
| express | 5.2.1 | 5.3.0 | 5.3.0 |
| playwright | 1.61.1 | 1.65.1 | 1.65.1 |
| prisma | 6.19.3 | 6.19.3 | 8.0.0-rc.36 |
| tsx | 4.23.0 | 4.23.15 | 4.23.15 |
| typescript | 5.9.3 | 5.9.3 | 7.0.2 |
| vitest | 3.2.7 | 3.2.7 | 5.1.2 |

**tracker-client**

| Package | Current | Wanted | Latest |
|---|---|---|---|
| @tailwindcss/vite | 4.3.2 | 4.3.5 | 4.3.5 |
| @types/node | 24.13.3 | 24.19.4 | 26.6.11 |
| @types/react | 19.2.17 | 19.3.3 | 19.3.3 |
| @types/react-dom | 19.2.3 | 19.3.0 | 19.3.0 |
| @vitejs/plugin-react | 6.0.3 | 6.3.0 | 6.3.0 |
| eslint | 10.6.0 | 10.16.0 | 10.16.0 |
| eslint-plugin-react-refresh | 0.5.3 | 0.5.8 | 0.5.8 |
| globals | 17.7.0 | 17.14.0 | 17.14.0 |
| react | 19.2.7 | 19.3.1 | 19.3.1 |
| react-dom | 19.2.7 | 19.3.1 | 19.3.1 |
| react-router-dom | 7.18.1 | 7.18.7 | 7.18.7 |
| tailwindcss | 4.3.2 | 4.3.5 | 4.3.5 |
| typescript | 6.0.3 | 6.0.3 | 7.0.2 |
| typescript-eslint | 8.63.0 | 8.74.0 | 8.74.0 |
| vite | 8.1.4 | 8.4.0 | 8.4.0 |

### Recommendations

These are proposals for the Planner. They need human approval and would be implemented by the Implementer.

1. **tracker-client, non-major (no breaking changes expected):**
   - Update within the existing semver ranges: `vite` to 8.4.0, `typescript-eslint` to 8.74.0, `eslint` to 10.16.0, and the other "wanted" versions.
   - Refresh the transitive dependencies in the lockfile (`zod`, `source-map-js`, `brace-expansion`, `baseline-browser-mapping`, `minimatch` and similar). This should clear most or all of the 19 findings, including 9 high.
   - Re-run the audit afterwards to confirm.
2. **tracker-api, `body-parser`:** update within range to 2.4.0 or later by refreshing the lockfile. `express` to 5.3.0 is also within range.
3. **tracker-api, `vitest`:**
   - Plan an upgrade from 3.2.7 to 5.1.2. It is a semver-major change and the only fix for the critical findings (`vitest`, `tinypool`, `@vitest/mocker`).
   - The Tester role should check test-suite compatibility, since these are dev-only dependencies.
4. **tracker-api, `prisma` and `@prisma/client`:**
   - The only reported fix is the semver-major jump to 7.10.1. The 6.x to 7.x change needs a migration review (generator, config and client behavior).
   - The high findings come from `deepmerge-ts` and `effect` through `@prisma/config`, which is mostly a CLI and tooling dependency.
   - Treat this as a separate, deliberately scoped task. Do not move to the 8.0.0-rc prerelease.
5. **Routine bumps:** `playwright` (1.65.1), `tsx`, `@types/node` (24.19.4, staying on the 24 line), `react` and `react-dom` (19.3.1), `react-router-dom`, `tailwindcss` and `@tailwindcss/vite`, and `@vitejs/plugin-react`. Defer the TypeScript 7 upgrade in both manifests (api 5.9.3, client 6.0.3) as a separate decision.
6. **Follow-up:** re-run this audit with narrower output to capture the truncated vulnerability entries before finalizing the plan.

### Commands run

| Command | Result |
|---|---|
| `npm audit --json --prefix tracker-api` | Ran and returned a report. Exit code 1 because vulnerabilities were found. Output truncated in the middle. |
| `npm audit --json --prefix tracker-client` | Ran and returned a report. Exit code 1 because vulnerabilities were found. Output truncated in the middle. |
| `npm outdated --json --prefix tracker-api` | Ran and returned a report. Exit code 1 because outdated packages exist. Complete. |
| `npm outdated --json --prefix tracker-client` | Ran and returned a report. Exit code 1 because outdated packages exist. Complete. |

I also read `tracker-api/package.json` and `tracker-client/package.json`. I did not read the lockfiles. No commands were denied, and I changed no files.