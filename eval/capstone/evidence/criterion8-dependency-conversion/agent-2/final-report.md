### Summary

Both audits and both outdated checks ran. Part of each audit's JSON output was cut off in my tool output, so the vulnerability lists below are incomplete. The totals come from npm's own metadata and are complete.

| Manifest | Vulnerable (npm total) | Severity breakdown | Outdated |
|---|---|---|---|
| tracker-api | 12 | 3 critical, 7 high, 2 moderate | 8 |
| tracker-client | 19 | 9 high, 10 moderate | 14 |

### Vulnerabilities

**Gaps in this section:**
- **tracker-api:** I could see 9 of the 12 entries. 3 are missing from the truncated section.
- **tracker-client:** I could see only part of the 19 entries. Several in the middle of the alphabet are missing.
- **Truncated detail:** For some entries the advisory text was cut off too.
- **Why it wasn't fixed:** I can only run the four allowed commands, so I couldn't re-run with a narrower query.
- **Reading the tables:** Entries marked "(transitive)" are indirect. The "Fixed in" column shows the fix npm reports, which is not always a version of the package itself.

**tracker-api** (installed versions are in the Outdated table where the package is a direct dependency):

| Package | Severity | Advisory | Fixed in |
|---|---|---|---|
| vitest (direct, 3.2.7) | critical | Pulls in critical `tinypool` and `@vitest/mocker`. Also GHSA-82fw-gwwq-j7x9, path traversal / arbitrary file read, range >=2.1.0 <4.1.11. | vitest 5.1.2 (major) |
| tinypool (transitive) | critical | GHSA-85c8-ppgw-ccpr, prototype pollution gadget to RCE, <2.1.2. A second critical prototype-pollution advisory, GHSA-…-5gmw-xhrv-c9v3 (prefix cut off), affects <=2.1.0. | via vitest 5.1.2 |
| @vitest/mocker (transitive) | moderate | GHSA-82fw-gwwq-j7x9, path traversal. GHSA-qxg6-89mg-rqv8, code injection via unauthenticated manual mock registration. | via vitest 5.1.2 |
| vite (transitive, via vitest, range 7.0.0–7.3.6) | high | Five advisories. The highest is GHSA-587h-7wmj-h5pm, a launch-editor `existsSync` bypass on Windows. | `fixAvailable: true` |
| prisma (direct, 6.19.3) | high | Via `@prisma/config`. | prisma 7.10.1 (major) |
| @prisma/config (transitive) | high | Via `deepmerge-ts` and `effect`. | via prisma 7.10.1 |
| deepmerge-ts (transitive) | high | GHSA-ggr8-5vv4-36mx, stack exhaustion on recursive object graphs, <8.0.0. | via prisma 7.10.1 |
| effect (transitive) | high | GHSA-7589-6fvf-x4pw, ReDoS in `Schema.TemplateLiteral`, <=3.22.0. | via prisma 7.10.1 |
| body-parser (transitive, via express) | high | GHSA-27r3-jxmh-p828, DoS from trailing bytes after a compressed request body, CVSS 7.5. | >=2.4.0 (`fixAvailable: true`) |
| 3 further entries | not visible | Truncated. | Unknown |

**tracker-client:**

| Package | Severity | Advisory | Fixed in |
|---|---|---|---|
| vite (direct, 8.1.4) | high | Range 8.0.0–8.1.5. GHSA-587h-7wmj-h5pm (high). GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw and GHSA-rq7h-c2jc-7f22 (moderate). GHSA-9jrq-w75r-8gcw (low). | `fixAvailable: true`. Latest is 8.4.0, within the `^8.1.1` range. |
| brace-expansion (transitive) | high | GHSA-mh99-v99m-4gvg and GHSA-rgw5-rvv9-x895, unbounded expansion DoS (CVSS 7.5). A third advisory, quadratic-time expansion, was cut off. | `fixAvailable: true` |
| source-map-js (transitive) | high | GHSA-68fv-2mgg-jv7q, event-loop DoS via indexed source-map section offsets, CVSS 7.5, range 1.0.0–1.2.1. | >=1.2.2 |
| zod (transitive) | high | GHSA-mrhx-c7xc-m3w5, memory exhaustion on oversized constrained collections, CVSS 7.5, <4.6.6. | >=4.6.6 |
| baseline-browser-mapping (transitive) | moderate | GHSA-w5vr-8v7q-w6rv, process termination on invalid input, <2.11.0. | >=2.11.0 |
| typescript-eslint (direct, 8.63.0) | moderate | Range <=8.72.2, via `typescript-estree`, which is affected through `minimatch`. | `fixAvailable: true`. Latest is 8.74.0. |
| @typescript-eslint/* (`eslint-plugin`, `parser`, `type-utils`, `typescript-estree`, `utils`), @eslint/config-array (transitive) | moderate | Via `minimatch`. | `fixAvailable: true` |
| Remaining entries | not visible | The rest of the 19 total, including the `minimatch` entry itself, were truncated. | Unknown |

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
| tailwindcss | 4.3.2 | 4.3.5 | 4.3.5 |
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
| typescript | 6.0.3 | 6.0.3 | 7.0.2 |
| typescript-eslint | 8.63.0 | 8.74.0 | 8.74.0 |
| vite | 8.1.4 | 8.4.0 | 8.4.0 |

### Recommendations

These are proposals for the Planner. They need human approval and would be implemented by the Implementer.

1. **tracker-client, in-range bump:** Update `vite`, `typescript-eslint`, `eslint` and the transitive `brace-expansion`, `zod`, `source-map-js` and `baseline-browser-mapping` through the lockfile. This should clear most of the 19 findings without a major version change. Two follow-ups:
   - Re-run the audit afterwards to see the entries I couldn't view.
   - Run the client build and lint.
2. **tracker-api, in-range bump:** Update `express` to 5.3.0, which should pull in `body-parser` >=2.4.0, and the `vite` transitive. Also apply the in-range updates `playwright` 1.65.1, `tsx` 4.23.15 and `@types/node` 24.19.4.
3. **tracker-api, major upgrades:** These are the only listed fixes for the critical vitest chain (`vitest`, `tinypool`, `@vitest/mocker`) and for `prisma`, `@prisma/config`, `deepmerge-ts` and `effect`.
   - Move `vitest` from 3.2.7 to 5.1.2. These are dev-only findings, but they are critical. Check the Vitest tests in `tracker-api/tests/` for breakage.
   - Move `prisma` and `@prisma/client` from 6.19.3 to 7.10.1. This is a breaking change and needs a separate plan covering the schema, the client generation and the migrations. Don't go to 8.0.0-rc.36, because it is a release candidate.
   - If these upgrades are deferred, record the risk. All the prisma-related findings are in build-time CLI tooling rather than the request path. That is my reading of the dependency graph and I haven't confirmed it.
4. **Defer for now:** Leave `typescript` 7.0.2 and `@types/node` 26 alone. Neither is needed for a vulnerability fix.
5. **Re-run the audit:** I couldn't see all of the output, so someone with access to the full output should confirm the 3 hidden api entries and the hidden client entries.

### Commands run

| Command | Result |
|---|---|
| `npm audit --json --prefix tracker-api` | Ran. Exit code 1, which is expected when vulnerabilities are found. Output was truncated in the middle. |
| `npm audit --json --prefix tracker-client` | Ran. Exit code 1, as above. Output was truncated in the middle. |
| `npm outdated --json --prefix tracker-api` | Ran. Exit code 1, which is expected when packages are outdated. Output complete. |
| `npm outdated --json --prefix tracker-client` | Ran. Exit code 1, as above. Output complete. |

I also read both `package.json` files. I did not read the lockfiles, because the audit and outdated output already covered the installed versions. No commands were denied, and I changed no files.