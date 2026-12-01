# Dependency Audit Report

**Data limitation:** The tool output for both `npm audit` runs was truncated in the middle (about 4 KB for tracker-api, about 8 KB for tracker-client). The totals below come from the audit metadata, which was complete. Per-package detail is missing for the truncated entries, and I did not work around it. Those entries are marked "not visible". The `npm outdated` output was complete.

## Summary

| Manifest | Vulnerable packages (total) | Critical | High | Moderate | Low | Outdated packages |
|---|---|---|---|---|---|---|
| tracker-api | 12 | 3 | 7 | 2 | 0 | 8 |
| tracker-client | 19 | 0 | 9 | 10 | 0 | 14 |

## Vulnerabilities

`npm audit` doesn't report installed versions. Where `npm outdated` gives a current version, I use it. Otherwise I show the affected range.

### tracker-api (visible entries only; 12 total)

| Package | Installed / affected range | Severity | Advisory | Fixed version | 
|---|---|---|---|---|
| vitest (direct, dev) | 3.2.7 (range 0.0.95–4.1.10) | critical | GHSA-82fw-gwwq-j7x9: path traversal / arbitrary file read via the `@vitest/mocker` redirect mock. It also pulls in the `tinypool` advisories. | 5.1.2 (semver-major) |
| tinypool (transitive) | <=2.1.1 | critical | GHSA-85c8-ppgw-ccpr: prototype pollution gadget to RCE in `run()` options. A second critical advisory, GHSA-5gmw-xhrv-c9v3 (CWE-1321, range <=2.1.0), is also visible, but its package name was cut off. | via vitest 5.1.2 |
| @vitest/mocker (transitive) | <=4.1.11 | moderate | GHSA-82fw-gwwq-j7x9 (path traversal) and GHSA-qxg6-89mg-rqv8 (code injection via unauthenticated manual mock registration) | via vitest 5.1.2 |
| body-parser (transitive, via express) | 2.0.0–2.3.0 | high | GHSA-27r3-jxmh-p828: DoS via trailing bytes after a compressed request body (CVSS 7.5) | 2.4.0 or later (non-major fix available) |
| prisma (direct, dev) | 6.19.3 | high | Inherited from `@prisma/config` | 7.10.1 (semver-major) |
| @prisma/config (transitive) | >=6.13.0-dev.1 | high | Inherited from `deepmerge-ts` and `effect` | via prisma 7.10.1 |
| deepmerge-ts (transitive) | <8.0.0 | high | GHSA-ggr8-5vv4-36mx: stack exhaustion when merging recursive object graphs | via prisma 7.10.1 |
| effect (transitive) | <=3.22.0 | high | GHSA-7589-6fvf-x4pw: ReDoS in the `Schema.TemplateLiteral` compiled regex | via prisma 7.10.1 |
| vite (transitive, via vitest) | 7.0.0–7.3.6 | high | Five advisories. The highest is GHSA-587h-7wmj-h5pm (launch-editor `fs.existsSync()` check bypass on Windows). The others are GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw, GHSA-9jrq-w75r-8gcw (low) and GHSA-rq7h-c2jc-7f22. | Non-major fix available |

Three of the 12 entries are not visible: the package carrying the GHSA-5gmw-xhrv-c9v3 advisory and two others. The severity counts above come from the metadata and include them.

### tracker-client (visible entries only; 19 total)

| Package | Installed / affected range | Severity | Advisory | Fixed version |
|---|---|---|---|---|
| vite (direct) | 8.1.4 (range 8.0.0–8.1.5) | high | Five advisories: GHSA-587h-7wmj-h5pm (high), GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw, GHSA-rq7h-c2jc-7f22 (moderate) and GHSA-9jrq-w75r-8gcw (low) | 8.4.0 (non-major) |
| zod (transitive) | <4.6.6 | high | GHSA-mrhx-c7xc-m3w5: memory exhaustion when validating oversized constrained collections (CVSS 7.5) | Non-major fix available |
| brace-expansion (transitive) | >=4.0.0 <5.0.9 | high | GHSA-mh99-v99m-4gvg and GHSA-rgw5-rvv9-x895 (DoS, CVSS 7.5). A third advisory, GHSA-… (quadratic-time expansion), was cut off. | Not visible |
| source-map-js (transitive) | 1.0.0–1.2.1 | high | GHSA-68fv-2mgg-jv7q: event-loop DoS via indexed source-map section offsets (CVSS 7.5) | Non-major fix available |
| baseline-browser-mapping (transitive) | >=2.0.0 <2.11.0 | moderate | GHSA-w5vr-8v7q-w6rv: process termination on invalid input (DoS) | Non-major fix available |
| typescript-eslint (direct) | 8.63.0 (range <=8.72.2) | moderate | Inherited from `typescript-estree` via `minimatch` | 8.74.0 |
| @typescript-eslint/eslint-plugin, parser, type-utils, typescript-estree, utils (transitive) | 6.16.0–8.72.2 | moderate | Inherited from `minimatch` | Fixed with typescript-eslint 8.74.0 |
| @eslint/config-array (transitive) | 0.23.0–0.23.5 | moderate | Inherited from `minimatch` | Non-major fix available |

Several other entries, including the `minimatch` advisory itself, are not visible. `fixAvailable` is `true` (non-major) for every visible tracker-client entry.

## Outdated dependencies

### tracker-api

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

### tracker-client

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

## Recommendations

These are proposals for the Planner. They need human approval and would be implemented by the Implementer.

1. **tracker-client, one in-range update batch (low risk).** Update the lockfile within the existing semver ranges: vite 8.4.0, typescript-eslint 8.74.0, and the transitive zod, brace-expansion, source-map-js, baseline-browser-mapping and minimatch. Every visible tracker-client advisory has a non-major fix. The same batch can take the other "wanted" bumps (tailwind, react, react-router-dom, eslint and so on). Afterwards, re-run the audit and `npm run build` and `npm run lint`.
2. **tracker-api, in-range update.** Update express to 5.3.0, which should bring body-parser to 2.4.0 or later and clear the high DoS advisory. Also take playwright 1.65.1, tsx 4.23.15 and @types/node 24.19.4. Run the Vitest suite afterwards.
3. **tracker-api, vitest 3.2.7 → 5.1.2 (semver-major).** This is the only fix for the three critical findings (vitest and tinypool). They affect dev and test tooling only, not production runtime. The Planner should check config and test compatibility, and ask for human approval before the change.
4. **tracker-api, prisma and @prisma/client 6.19.3 → 7.10.1 (semver-major).** This clears the high findings in `@prisma/config`, `deepmerge-ts` and `effect`. Prisma 7 has breaking changes (the schema, client generation and config). It needs its own plan, migration check and tests. `latest` for prisma is 8.0.0-rc.36, a pre-release, so don't target it.
5. **Hold typescript 7.0.2 and @types/node 26.** Neither is needed for any security fix. Treat them as separate, optional work.
6. **Re-run the audit with complete output.** Once the Orchestrator can supply untruncated output, repeat the audit to fill the gaps in the vulnerability tables above.

## Commands run

All four are the permitted commands. The non-zero exit code on each is normal for `npm audit` and `npm outdated` when they find issues. Each command still returned its JSON.

| Command | Result |
|---|---|
| `npm audit --json --prefix tracker-api` | Ran, exit 1 (vulnerabilities found). Output truncated in the middle. |
| `npm audit --json --prefix tracker-client` | Ran, exit 1 (vulnerabilities found). Output truncated in the middle. |
| `npm outdated --json --prefix tracker-api` | Ran, exit 1 (outdated packages found). Output complete. |
| `npm outdated --json --prefix tracker-client` | Ran, exit 1 (outdated packages found). Output complete. |

I also read `tracker-api/package.json` and `tracker-client/package.json`. I did not read the lockfiles, because the audit and outdated output covers installed versions. Nothing was installed, changed or created, and no commands were denied.