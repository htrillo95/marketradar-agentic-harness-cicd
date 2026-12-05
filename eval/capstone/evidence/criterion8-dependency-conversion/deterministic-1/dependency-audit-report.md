# Dependency audit report

Status: ok

### Summary

- tracker-api: vulnerable packages: 12 (critical 3, high 7, moderate 2, low 0, info 0); outdated packages: 8
  - lockfile tracker-api/package-lock.json: loaded
- tracker-client: vulnerable packages: 19 (critical 0, high 9, moderate 10, low 0, info 0); outdated packages: 15
  - lockfile tracker-client/package-lock.json: loaded

### Vulnerabilities

| Package | Installed | Severity | Advisory | Fixed | Manifest |
|---|---|---|---|---|---|
| @prisma/config | 6.19.3 | high | via deepmerge-ts; via effect | prisma@7.10.1 (semver-major) | tracker-api |
| @vitest/mocker | 3.2.7 | moderate | Vitest: Code injection via unauthenticated manual mock registration (https://github.com/advisories/GHSA-qxg6-89mg-rqv8); Vitest: Path Traversal / Arbitrary File Read via @vitest/mocker Redirect Mock (https://github.com/advisories/GHSA-82fw-gwwq-j7x9) | vitest@5.1.2 (semver-major) | tracker-api |
| body-parser | 2.3.0 | high | body-parser vulnerable to Denial of Service via trailing bytes after a compressed request body (https://github.com/advisories/GHSA-27r3-jxmh-p828) | available | tracker-api |
| deepmerge-ts | 7.1.5 | high | DeepmergeTS has stack exhaustion when merging recursive object graphs (https://github.com/advisories/GHSA-ggr8-5vv4-36mx) | prisma@7.10.1 (semver-major) | tracker-api |
| effect | 3.21.0 | high | Effect: ReDoS in Schema.TemplateLiteral compiled regex (https://github.com/advisories/GHSA-7589-6fvf-x4pw) | prisma@7.10.1 (semver-major) | tracker-api |
| prisma | 6.19.3 | high | via @prisma/config | prisma@7.10.1 (semver-major) | tracker-api |
| proxy-addr | 2.0.7 | critical | proxy-addr vulnerable to IP spoofing via IPv4-mapped IPv6 trust subnet (https://github.com/advisories/GHSA-jqcg-44mw-7w3h) | available | tracker-api |
| qs | 6.15.3 | moderate | qs : qs.stringify with arrayFormat 'comma' throws an uncaught TypeError on array elements carrying a non-callable own toString (DoS) (https://github.com/advisories/GHSA-6pq8-jhm2-2vcw); qs array-limit bypass via bracket-key comma parsing (https://github.com/advisories/GHSA-x5fp-wj9c-mxmx); qs: Denial of Service via Attacker Controlled isBuffer (https://github.com/advisories/GHSA-4mjr-xmp4-gh2g) | available | tracker-api |
| source-map-js | 1.2.1 | high | source-map-js allows event-loop denial of service through indexed source-map section offsets (https://github.com/advisories/GHSA-68fv-2mgg-jv7q) | available | tracker-api |
| tinypool | 1.1.1 | critical | Tinypool: Prototype Pollution Gadget to RCE in run() options (https://github.com/advisories/GHSA-85c8-ppgw-ccpr); Tinypool: Prototype Pollution gadget in worker options leads to Remote Code Execution (https://github.com/advisories/GHSA-5gmw-xhrv-c9v3) | vitest@5.1.2 (semver-major) | tracker-api |
| vite | 7.3.6 | high | Vite: Cross origin script execution through Vite custom middleware (https://github.com/advisories/GHSA-9jrq-w75r-8gcw); Vite: Files outside `server.fs.allow` could be served when project paths match system paths on non-Windows machine (https://github.com/advisories/GHSA-rq7h-c2jc-7f22); launch-editor: Editor CLI flag misinterpretation causing arbitrary command execution for some editors (https://github.com/advisories/GHSA-r825-w8mm-5pxw); launch-editor: `fs.existsSync()` existence check can be bypassed on Windows (https://github.com/advisories/GHSA-587h-7wmj-h5pm); launch-editor: escapeCmdArgs() omits % escaping on Windows (https://github.com/advisories/GHSA-698v-4r3x-3vcv) | available | tracker-api |
| vitest | 3.2.7 | critical | Vitest: Path Traversal / Arbitrary File Read via @vitest/mocker Redirect Mock (https://github.com/advisories/GHSA-82fw-gwwq-j7x9); via @vitest/mocker; via tinypool | vitest@5.1.2 (semver-major) | tracker-api |
| @eslint/config-array | 0.23.5 | moderate | via minimatch | available | tracker-client |
| @typescript-eslint/eslint-plugin | 8.63.0 | moderate | via @typescript-eslint/type-utils; via @typescript-eslint/utils | available | tracker-client |
| @typescript-eslint/parser | 8.63.0 | moderate | via @typescript-eslint/typescript-estree | available | tracker-client |
| @typescript-eslint/type-utils | 8.63.0 | moderate | via @typescript-eslint/typescript-estree; via @typescript-eslint/utils | available | tracker-client |
| @typescript-eslint/typescript-estree | 8.63.0 | moderate | via minimatch | available | tracker-client |
| @typescript-eslint/utils | 8.63.0 | moderate | via @typescript-eslint/typescript-estree | available | tracker-client |
| baseline-browser-mapping | 2.10.42 | moderate | baseline-browser-mapping process termination on invalid input causes denial of service (https://github.com/advisories/GHSA-w5vr-8v7q-w6rv) | available | tracker-client |
| brace-expansion | 5.0.7 | high | brace-expansion: DoS via unbounded expansion length causing an out-of-memory process crash (https://github.com/advisories/GHSA-mh99-v99m-4gvg); brace-expansion: DoS via unbounded intermediate arrays, bypassing the CVE-2026-14257 mitigation (https://github.com/advisories/GHSA-rgw5-rvv9-x895); brace-expansion: DoS via uncontrolled recursion in parseCommaParts causing stack exhaustion (https://github.com/advisories/GHSA-6j4f-fj2g-mc7p); brace-expansion: DoS via uncontrolled recursion on nested brace groups causing stack exhaustion (https://github.com/advisories/GHSA-qhr7-859c-m2p7); brace-expansion: Quadratic-time expansion of the `{a},b}` rewrite causes CPU denial of service (https://github.com/advisories/GHSA-q2hr-2g5m-vwhr) | available | tracker-client |
| browserslist | 4.28.5 | high | Browserslist: Unbounded memory growth (no cache eviction) via distinct query results, leading to eventual OOM (https://github.com/advisories/GHSA-c83g-rgw3-j3cx); Browserslist: Uncaught crash / prototype write via untrusted browserslist-stats.json custom stats (normalizeStats) (https://github.com/advisories/GHSA-73wf-gq98-2v4g) | available | tracker-client |
| eslint | 10.6.0 | moderate | via minimatch | available | tracker-client |
| minimatch | 10.2.5 | moderate | minimatch has potential denial of service via globparts amplification (https://github.com/advisories/GHSA-g3hv-75wg-m249) | available | tracker-client |
| nanoid | 3.3.15 | high | nanoid: custom generators can loop indefinitely when size is zero (https://github.com/advisories/GHSA-2v37-7h3g-55p8); nanoid: non-secure generators can loop indefinitely with negative size (https://github.com/advisories/GHSA-28wg-ghj8-5hjv) | available | tracker-client |
| postcss | 8.5.16 | high | PostCSS: Path Traversal in Previous Source Map Auto-Loading (sourceMappingURL) leads to Arbitrary .map File Disclosure (https://github.com/advisories/GHSA-r28c-9q8g-f849); PostCSS: incomplete fix of GHSA-6g55-p6wh-862q — attacker-controlled sourceMappingURL reads arbitrary .map files when `from` is unset (https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) | available | tracker-client |
| react-router | 7.18.1 | high | React Router: RSC Mode CSRF Bypass Allows Action Execution Before 400 Response (https://github.com/advisories/GHSA-qwww-vcr4-c8h2) | available | tracker-client |
| react-router-dom | 7.18.1 | high | via react-router | available | tracker-client |
| source-map-js | 1.2.1 | high | source-map-js allows event-loop denial of service through indexed source-map section offsets (https://github.com/advisories/GHSA-68fv-2mgg-jv7q) | available | tracker-client |
| typescript-eslint | 8.63.0 | moderate | via @typescript-eslint/eslint-plugin; via @typescript-eslint/parser; via @typescript-eslint/typescript-estree; via @typescript-eslint/utils | available | tracker-client |
| vite | 8.1.4 | high | Vite: Cross origin script execution through Vite custom middleware (https://github.com/advisories/GHSA-9jrq-w75r-8gcw); Vite: Files outside `server.fs.allow` could be served when project paths match system paths on non-Windows machine (https://github.com/advisories/GHSA-rq7h-c2jc-7f22); launch-editor: Editor CLI flag misinterpretation causing arbitrary command execution for some editors (https://github.com/advisories/GHSA-r825-w8mm-5pxw); launch-editor: `fs.existsSync()` existence check can be bypassed on Windows (https://github.com/advisories/GHSA-587h-7wmj-h5pm); launch-editor: escapeCmdArgs() omits % escaping on Windows (https://github.com/advisories/GHSA-698v-4r3x-3vcv) | available | tracker-client |
| zod | 4.4.3 | high | Zod can exhaust memory while validating oversized constrained collections (https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) | available | tracker-client |

### Outdated dependencies

| Package | Current | Wanted | Latest | Manifest |
|---|---|---|---|---|
| @prisma/client | 6.19.3 | 6.19.3 | 7.10.1 | tracker-api |
| @types/node | 24.13.3 | 24.19.4 | 26.6.11 | tracker-api |
| express | 5.2.1 | 5.3.0 | 5.3.0 | tracker-api |
| playwright | 1.61.1 | 1.65.1 | 1.65.1 | tracker-api |
| prisma | 6.19.3 | 6.19.3 | 8.0.0-rc.36 | tracker-api |
| tsx | 4.23.0 | 4.23.15 | 4.23.15 | tracker-api |
| typescript | 5.9.3 | 5.9.3 | 7.0.2 | tracker-api |
| vitest | 3.2.7 | 3.2.7 | 5.1.2 | tracker-api |
| @tailwindcss/vite | 4.3.2 | 4.3.5 | 4.3.5 | tracker-client |
| @types/node | 24.13.3 | 24.19.4 | 26.6.11 | tracker-client |
| @types/react | 19.2.17 | 19.3.3 | 19.3.3 | tracker-client |
| @types/react-dom | 19.2.3 | 19.3.0 | 19.3.0 | tracker-client |
| @vitejs/plugin-react | 6.0.3 | 6.3.0 | 6.3.0 | tracker-client |
| eslint | 10.6.0 | 10.16.0 | 10.16.0 | tracker-client |
| eslint-plugin-react-refresh | 0.5.3 | 0.5.8 | 0.5.8 | tracker-client |
| globals | 17.7.0 | 17.14.0 | 17.14.0 | tracker-client |
| react | 19.2.7 | 19.3.1 | 19.3.1 | tracker-client |
| react-dom | 19.2.7 | 19.3.1 | 19.3.1 | tracker-client |
| react-router-dom | 7.18.1 | 7.18.7 | 7.18.7 | tracker-client |
| tailwindcss | 4.3.2 | 4.3.5 | 4.3.5 | tracker-client |
| typescript | 6.0.3 | 6.0.3 | 7.0.2 | tracker-client |
| typescript-eslint | 8.63.0 | 8.74.0 | 8.74.0 | tracker-client |
| vite | 8.1.4 | 8.4.0 | 8.4.0 | tracker-client |

### Recommendations

- [tracker-api] @prisma/config (high): upgrade to prisma@7.10.1 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-api] @vitest/mocker (moderate): upgrade to vitest@5.1.2 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-api] body-parser (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-api] deepmerge-ts (high): upgrade to prisma@7.10.1 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-api] effect (high): upgrade to prisma@7.10.1 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-api] prisma (high): upgrade to prisma@7.10.1 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-api] proxy-addr (critical): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-api] qs (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-api] source-map-js (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-api] tinypool (critical): upgrade to vitest@5.1.2 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-api] vite (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-api] vitest (critical): upgrade to vitest@5.1.2 (semver-major). Requires human approval; implemented by the Implementer.
- [tracker-client] @eslint/config-array (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] @typescript-eslint/eslint-plugin (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] @typescript-eslint/parser (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] @typescript-eslint/type-utils (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] @typescript-eslint/typescript-estree (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] @typescript-eslint/utils (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] baseline-browser-mapping (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] brace-expansion (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] browserslist (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] eslint (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] minimatch (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] nanoid (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] postcss (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] react-router (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] react-router-dom (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] source-map-js (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] typescript-eslint (moderate): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] vite (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-client] zod (high): a fix is available; upgrade to a patched version. Requires human approval; implemented by the Implementer.
- [tracker-api] @prisma/client: upgrade from 6.19.3 to 6.19.3 (wanted) or 7.10.1 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] @types/node: upgrade from 24.13.3 to 24.19.4 (wanted) or 26.6.11 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] express: upgrade from 5.2.1 to 5.3.0 (wanted) or 5.3.0 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] playwright: upgrade from 1.61.1 to 1.65.1 (wanted) or 1.65.1 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] prisma: upgrade from 6.19.3 to 6.19.3 (wanted) or 8.0.0-rc.36 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] tsx: upgrade from 4.23.0 to 4.23.15 (wanted) or 4.23.15 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] typescript: upgrade from 5.9.3 to 5.9.3 (wanted) or 7.0.2 (latest). Requires human approval; implemented by the Implementer.
- [tracker-api] vitest: upgrade from 3.2.7 to 3.2.7 (wanted) or 5.1.2 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] @tailwindcss/vite: upgrade from 4.3.2 to 4.3.5 (wanted) or 4.3.5 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] @types/node: upgrade from 24.13.3 to 24.19.4 (wanted) or 26.6.11 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] @types/react: upgrade from 19.2.17 to 19.3.3 (wanted) or 19.3.3 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] @types/react-dom: upgrade from 19.2.3 to 19.3.0 (wanted) or 19.3.0 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] @vitejs/plugin-react: upgrade from 6.0.3 to 6.3.0 (wanted) or 6.3.0 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] eslint: upgrade from 10.6.0 to 10.16.0 (wanted) or 10.16.0 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] eslint-plugin-react-refresh: upgrade from 0.5.3 to 0.5.8 (wanted) or 0.5.8 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] globals: upgrade from 17.7.0 to 17.14.0 (wanted) or 17.14.0 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] react: upgrade from 19.2.7 to 19.3.1 (wanted) or 19.3.1 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] react-dom: upgrade from 19.2.7 to 19.3.1 (wanted) or 19.3.1 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] react-router-dom: upgrade from 7.18.1 to 7.18.7 (wanted) or 7.18.7 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] tailwindcss: upgrade from 4.3.2 to 4.3.5 (wanted) or 4.3.5 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] typescript: upgrade from 6.0.3 to 6.0.3 (wanted) or 7.0.2 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] typescript-eslint: upgrade from 8.63.0 to 8.74.0 (wanted) or 8.74.0 (latest). Requires human approval; implemented by the Implementer.
- [tracker-client] vite: upgrade from 8.1.4 to 8.4.0 (wanted) or 8.4.0 (latest). Requires human approval; implemented by the Implementer.

### Commands run

| Command | Input | Result |
|---|---|---|
| npm audit --json --prefix tracker-api | /tmp/criterion8-measurement/20261201T025818Z/npm-before/audit-api.json | parsed |
| npm audit --json --prefix tracker-client | /tmp/criterion8-measurement/20261201T025818Z/npm-before/audit-client.json | parsed |
| npm outdated --json --prefix tracker-api | /tmp/criterion8-measurement/20261201T025818Z/npm-before/outdated-api.json | parsed |
| npm outdated --json --prefix tracker-client | /tmp/criterion8-measurement/20261201T025818Z/npm-before/outdated-client.json | parsed |
