# Delivery roadmap

Current state: initial repository and feature branch created; design baseline under review. No frontend build or integration has been verified.

1. Define shared TypeScript and language-neutral API/realtime contracts.
2. Build frontend foundation on feature/frontend-foundation: React/TypeScript/Vite, routing, reusable UI, AG Grid Community, mock transport, quality checks.
3. Implement Dashboard, Orders and Alerts using deterministic fictional fixtures; validate large centred order modal, live sorting and missing-data behaviour.
4. Finalize data dictionary and create a separate synthetic generator v2. Preserve the original schema independently. Add metadata/reference-price and market-price feeds only as required; add lifecycle/fill reports when semantics are agreed.
5. Extend .NET backend: read-only polling, indexed single-writer state, derived metrics, extensible monitoring rules, query models, tests.
6. Integrate HTTP snapshots and SignalR deltas; test revision gaps, reconnect and session rollover.
7. Benchmark realistic synthetic workloads and integrate OpenTelemetry with a separate observability viewer.

## Open assumptions

Reference price definition, release versus generation semantics, cancellation treatment, schedule quantity convention, source timezone, ordering/late arrivals, real throughput and alert thresholds are not established. Keep assumptions explicit and configurable. Use only fictional workloads in this public repository; never record confidential operational figures.

## Working agreements

Small feature branches and logical Conventional Commits; reviewable pull requests; no direct feature commits or force pushes to main. Documentation changes follow the same review process. Do not claim tests passed unless run. Use public-safe sample data only.

## Foundation v0.4
The integration baseline is followed by a dedicated Algo Monitoring foundation refactor: explicit monitored target ownership, alert lifecycle and rule outcomes, narrow ports, outbound source/publisher adapters, glossary and test-first regressions. Next changes should use this foundation and add behaviour tests before expanding feeds or alert rules. Do not infer actual release/fill semantics from the simulator.

## Pre-benchmark refinement
Configuration ownership, current-clock incremental quantities, immutable snapshot reuse and bounded asynchronous publication are implemented before performance measurement. Preserve the previous baseline commit for comparison. Benchmark ingestion/query overlap, allocations, aggregation, publication queue saturation, slow consumers and browser latency next. Use only independent synthetic workloads. Do not add further optimizations without evidence.

## Live-only frontend
Remove the built-in browser simulator before measuring latency. All runtime observations and alert decisions come from the separate simulator and backend. Preserve historical prototypes and test fixtures. Next: controlled workload generator, baseline comparisons, publication and browser measurements. No performance results claimed yet.

## Continuous workload baseline
YAML-driven continuous simulator, guarded repeat-run reset and schedule-shortfall terminology precede benchmarks. Benchmark requested versus committed rates, delayed visibility, overlap query amplification, heap and cache growth, alerts and frontend latency.
