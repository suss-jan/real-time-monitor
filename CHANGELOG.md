# Changelog

Record user-visible and verification-relevant changes here. Each published manifest
identifies the committed source tree; the manifest itself is excluded from its inventory.

## 2026-12-10 — Offline source verification
- Add root manifest, read-only offline verifier and default launcher preflight.
- Add explicit --skip-verify for intentional local source edits; strict verification
  fails on configuration changes too.
- Detect missing, modified and unexpected source files; tolerate Windows CRLF and UTF-8 BOM.
- Add verifier regression tests and strict integration CI check.
- No monitoring logic, schema, API or production runtime dependency changed.

## 2026-12-10 — Local-run preflight and functional workload
- Scope default verification to requested runtime/test/benchmark inputs; ignore omitted docs and unrelated tests.
- Report existing source differences as advisory, not proven run failures; missing/unexpected relevant inputs still block. Strict CI remains exact.
- Build only the API project on normal launch.
- Show pending generation count when actual parent lifecycle is unavailable, without treating child generation as a fill.
- Balance the default functional simulator workload; warn when scheduled demand exceeds generation budget.

## Earlier integrated changes
- Continuous YAML-configured simulator with guarded reset at a fixed database path;
  deterministic scenario replay retained for regression checks.
- Schedule-shortfall terminology, live-only frontend, incremental quantity cache,
  immutable snapshot reuse and asynchronous bounded publication.
- Root launcher, uv-managed development environment, synthetic benchmark profiles,
  permanent benchmark reports and independent append-position source retrieval.
- See [performance decisions](docs/performance/PERFORMANCE.md) and [ADRs](docs/decisions/).

## Independent local benchmark measurement corrections

- Measure backend CPU from the warm-up boundary and divide by the actual monotonic sample interval; the prior numerator omitted the first 100 ms. Applies equally to all stacks.
- Retain an incomplete trial in consolidated JSON and HTML when execution aborts, with its exception type and fixture identity. Raw logs remain local pending sanitisation.

- Completed the independent 72-trial local evaluation: 67 passed, five retained failures. Published synthetic raw samples, matched-group analysis, memory findings and clock limitations.
- Added visible clock-drift diagnostics and poll counts to the report, a single local validation script. CI workflow changes are excluded because the publishing token lacks workflow scope.
