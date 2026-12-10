# Changelog

Record user-visible and verification-relevant changes here. Each published manifest
identifies the committed source tree; the manifest itself is excluded from its inventory.

## 2026-12-11 — Benchmark evidence and measurement hardening
- Port independent PR #13 CPU-window, incomplete-result, clock diagnostics and dependency lock fixes.
- Add phase-aware failure journals, explicit teardown marker, narrow expected-disconnect policy and focused regressions, including early startup and missing clock endpoints.
- Run smoke through the extracted standalone bootstrap; preserve historical evidence without mixing UI/cache revisions.

## 2026-12-11 — Matched AG Grid benchmark
- Match the reference blotter's AG Grid version and 25 ms async transaction policy in all three benchmark stacks.
- Validate actual visible cells before recording T4; keep previous HTML-table results separate.
- Refresh the standalone bootstrap and verify embedded source equality in smoke CI.
- No backend engine, transport or fixture changes.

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
