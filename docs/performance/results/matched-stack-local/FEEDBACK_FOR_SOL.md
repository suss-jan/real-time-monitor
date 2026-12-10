# Review feedback for Sol

The current 72-trial primary run should finish unchanged. Do not restart it or mix corrected reruns into its results. The running implementation is commit 87762e8c1dc72eee52eeea98dd150b1e526609c7, based on ab16ce1f71b14d46143409ae60ba1cea0523844f.

## Priority fixes and review items

1. **Timestamp and classify backend failures.** Python normal/20 sessions/seed 43 recorded one backend failure, although all measured records arrived, revisions had no gaps, and intermediate/final calculations and alerts matched. The current counter includes shutdown and has no timestamps or exception classification. A disconnect/publication shutdown race is possible but unproven. Keep this trial failed. Add phase-aware failure evidence equally to all transports, with a focused regression test; do not silently waive the failure.
2. **Make clock instability visible.** Browser before/after clock offset changes reached about 23 ms in the completed normal-load block. Correctness PASS is not timing calibration. Display offset changes and bounds prominently; qualify browser cross-process T3/end-to-end/alert comparisons. Keep raw signed samples; do not invent a post-hoc correction from two endpoint probes. T4 uses one browser clock.
3. **Preserve measurement fixes already committed.** 5e9a666 aligns CPU sampling with the warm-up boundary, divides by the actual monotonic sampling interval, and retains incomplete trials in JSON/HTML. The injected-failure regression test passed. Review these changes rather than rewriting them.
4. **Document the macOS startup workaround.** Default .NET startup stalled in FSEventStreamCreate/watch_all_parents/open. Disabling DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE for both .NET transports allowed all smoke trials to pass. Preserve the original incomplete smoke. No calculation engine change was needed.
5. **Keep comparisons matched.** Exclude an entire three-stack group from comparison bars if any candidate fails. Preserve every failed trial in evidence. Report sample counts, repetition ranges and render correlation; do not pool correlated child samples into misleading confidence intervals.
6. **Do not infer memory causes from RSS alone.** Normal-load sampled peaks were roughly Python 51–52 MiB, native .NET 127–131 MiB, SignalR 131–135 MiB. Verify persistence over the remaining workloads. Startup/loaded/peak RSS can suggest baseline hosting and cache contributions, but cannot isolate GC, object representation or connection infrastructure without separate controls.

## Validation already completed

- Native ARM64 setup: Apple M3 Ultra, 28 cores, 96 GiB RAM; macOS 26.5.1.
- Release build passed.
- Generator tests: 10 passed. Matched fixture/report/failure-retention tests: 4 passed.
- Exact calculation parity: all four fixtures passed, including every intermediate delta/snapshot for both engines.
- Successful smoke: all three stacks, 30 sessions, no missing data, gaps, row or alert mismatches.
- HTML report browser checks and visual inspection passed.
- One earlier smoke startup failure is retained separately.

Do not repeat these checks unless relevant implementation changes or new failures justify it. The primary matrix is already executing sequentially with raw samples, 100 ms polling and no live diagnostics. Review it after completion. No 50 ms comparison is justified until failure attribution and clock limitations are understood.

## Final handoff status

All 72 primary trials completed: 67 passed and five failed on backend counters. See FINDINGS.md for all failed scenarios and final conclusions. Raw percentile and fixture audits passed. The final HTML report passed all eight scenario filter checks with no JavaScript errors. No benchmarks were rerun. Browser clock shifts reached 32.842 ms; Python peak RSS was lower in all 24 matched groups. The results and proposed corrections are ready for independent PR review; do not merge automatically.
