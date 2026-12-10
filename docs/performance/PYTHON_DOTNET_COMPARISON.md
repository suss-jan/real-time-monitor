# Initial paired Python / .NET benchmark results

**Status: passed initial synthetic pilot; technology decision pending.** 10 December 2026. [Experiment source @ aac96af](https://github.com/suss-jan/real-time-monitor/tree/aac96af215da0d07a1cdb6de6106c3c627038598/experiments/python-backend) · [Successful CI](https://github.com/suss-jan/real-time-monitor/actions/runs/48573408991) · [Raw CI artifact](https://github.com/suss-jan/real-time-monitor/actions/runs/48573408991/artifacts/16416739740) · [Permanent comparison JSON](results/python-dotnet-pilot-001.json).

## Method

One Linux GitHub Actions runner (4 logical CPUs); conventional CPython 3.12.16, FastAPI/Uvicorn native WebSocket; existing ASP.NET Core net10.0 application with SignalR JSON protocol (reported SDK 11.0.100; exact executing runtime patch not separately recorded). Deterministic synthetic fixture prepared offline using the same generator, replayed into separate fresh SQLite databases. One backend at a time, alternate trial order; 100 ms source batches and poll delay, identical schedule-shortfall rule, base-mode cache/projection, two clients, 2 s warm-up, 8 s measured window, 2 s replay drain. One trial per profile/candidate. No metadata/price rules, real upstream, UI paint or production environment. All quantities are independently synthetic.

## Results

| Profile | Backend | Committed children/s | Worst client P95 (ms) | Worst client P99 (ms) | Source query P95 (ms) | State apply P95 (ms) | Peak sampled RSS (MiB) | CPU (% of one logical core) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| smoke | dotnet | 40.00 | 59.20 | 61.79 | 0.509 | 0.328 | 121.66 | 17.38 |
| smoke | python | 40.00 | 95.99 | 102.72 | 0.180 | 0.453 | 46.95 | 1.50 |
| standard | python | 200.00 | 100.30 | 106.33 | 0.260 | 1.467 | 51.19 | 2.62 |
| standard | dotnet | 200.00 | 99.60 | 105.25 | 0.538 | 0.575 | 136.92 | 16.13 |
| stress | dotnet | 599.75 | 106.07 | 112.94 | 0.858 | 1.274 | 137.33 | 20.62 |
| stress | python | 599.75 | 108.70 | 119.12 | 0.419 | 3.507 | 59.86 | 5.12 |

Receipt latency: pre-commit monotonic timestamp (approximate availability, includes write overhead) to first client receipt of a measured child ID. Not alert-specific latency. CPU uses process CPU seconds over nominal measured duration; RSS sampled on the measured window. Different framework/serialization/transport, scheduler and telemetry overheads are part of the result, not a controlled pure-language benchmark. Queue sampling frequency differs, so do not compare reported queue maximum directly.

### Correctness

| Profile | Measured child IDs per backend | Final Targets per backend | Missing IDs / gaps across two clients (both backends) | Final per-target state and open alert set |
|---|---:|---:|---|---|
| Smoke | 320 | 66 | 0 / 0 | Pass |
| Standard | 1,600 | 380 | 0 / 0 | Pass |
| Stress | 4,798 | 880 | 0 / 0 | Pass |

Golden final comparison covers parent identity, due expected/gross generated quantity, child count, monitoring status, shortfall and open schedule-alert set/dashboard total. Five Python engine unit tests passed. One .NET standard client ignored one duplicate revision. Both received the same 4,798 measured children in stress (599.75/s; fixture did not commit exactly 4,800). Source facts retrieved were equal for paired trials: 569, 2,878, 8,214. No recorded .NET failure counters; Python does not yet expose equivalent failure counters.

Alert update counts for whole trial were equal in smoke (919/client) and standard (4,914/client). Stress differed (.NET 12,120; Python 12,081/client). Poll grouping and timing may explain the difference; this was not an exact transition-by-transition oracle, and intermediate alert delivery parity remains unverified.

## Interpretation

- Both achieved the offered fixture rate, with zero observed missing children/revision gaps and matching final rule values.
- .NET state apply P95 was faster in each trial; at stress 1.274 vs 3.507 ms (~2.75x faster). Query P95 was lower in Python. These are stage timings, not general language speed claims.
- Receipt tails were broadly similar at standard/stress; at smoke .NET was faster in this run. A 100 ms poll interval and phase can dominate sub-millisecond or few-millisecond compute differences.
- Python used lower sampled process RSS and CPU in this particular slice. This does not establish production efficiency; .NET has richer optional features, instrumentation and SignalR overhead.
- No final selection on one short run. Test repeated long-duration, growing cache, fanout, correction/reconciliation, restart, slow-consumer and actual approved source/host. Add an alert-specific detection-to-receipt oracle and equivalent failure instrumentation. Assess maintainability and platform approval.

## Decision

Both remain credible candidates. Use the pilot to show feasibility, not to award final technology scores. A stronger .NET argument would be state evaluation headroom, existing frontend transport compatibility and organisational support if confirmed; a Python argument would be lower sampled resource use, straightforward implementation and demonstrated sufficient capacity in the tested slice. Final choice depends on verified requirements and environment.
