# Market-open local evaluation

All three sequential 30-minute trials completed and passed: 95,000 measured work orders per stack, 30 clients, seed 42, identical verified fixture SHA-256. No missing measured records, revision gaps, intermediate row/alert mismatches or unexpected backend failures. Tested revision fac3376114180ab8fcf70b4fc7ef688afaf69563. This AG Grid run is separate from historical PR #13.

| Metric | Python WS | .NET WS | .NET SignalR |
|---|---:|---:|---:|
| Peak sampled RSS MiB | 202.19 | 606.55 | 616.78 |
| CPU % of one core | 4.61 | 4.02 | 4.82 |
| T2 P95 ms | 2.223 | 0.861 | 0.827 |
| T1 P95 ms | 100.959 | 229.997 | 225.961 |
| Lightweight T3 P95 ms | 4.626 | 3.355 | 3.585 |
| Browser T4 P95 ms | 95.0 | 184.5 | 184.4 |
| Actual poll-start interval median ms | 103.325 | 233.033 | 231.411 |
| Browser child/revision render correlation | 78.10% | 94.17% | 93.29% |

## Findings

Python's sampled peak RSS was about one-third of .NET's. .NET calculation P95 was lower, but there was a major cadence difference despite the same configured 100 ms post-work delay: roughly 17,356 Python polls versus 8,290/8,377 .NET polls. Do not attribute T1/T4 or CPU differences solely to engine speed. Investigate actual scheduling and time outside the query/Apply timers before recommending a stack. No causal explanation for the cadence difference has yet been established.

Memory and T2 grew with retained state. First-to-last minute T2 P95 rose from 0.445 to 2.881 ms for Python, 0.300 to 1.138 ms for .NET WS, and 0.301 to 1.099 ms for SignalR. End-of-window RSS was approximately 175/559/563 MiB, below sampled peaks; this is not proof of a leak. Sixty full reconciliations occurred in each measurement window. Full-query maxima were approximately 122/93/89 ms. These reconcile growing retained source state and should be analysed separately from incremental reads.

All 10,000 opening orders were committed by approximately 1.003/1.005/1.005 seconds and mapped by 1.104/1.254/1.024 seconds from scheduled opening. All clients received the full opening cohort. A trustworthy all-client completion timestamp was unavailable for Python and native .NET because browser clock quality was unstable; SignalR reported 1.044 seconds. These measure cohort completion, not a sustained backlog-recovery criterion.

Sampled queue depth never exceeded one. Writer lag P95 was 2.748/2.826/2.830 ms; maxima were 96/61/166 ms. Minute committed counts use actual wall-clock windows and can straddle planned minute boundaries; whole-run counts remained exact.

Python and native .NET browser clock quality was unstable, with maximum observed offset ranges approximately 47 ms. Their browser E2E and visible-alert timings are correctly null/excluded. SignalR calibration passed, but its E2E P95 of 369.984 ms has no valid three-stack counterpart. T4 is same-browser monotonic timing and includes AG Grid batching, DOM verification and scheduling. It does not prove every child was displayed. Do not rank cross-process browser latency across these trials.

## Execution and evidence limitations

The independent macOS-supervised process survived the whole workload with checks only every 30 minutes. The launchctl submit job unexpectedly attempted relaunch after completion; the existing-output guard rejected it before any repeat workload. Consequently the wrapper's final exit marker was overwritten with 1. This is a supervisor bookkeeping issue, not a failed completed trial. The job has been removed. Future launches should use an explicit launchd configuration with KeepAlive=false and a write-once completion marker.

The earlier interrupted attempt and startup smoke failures remain in their original locations. This successful dataset was not substituted for them. The original evidence review did not rerun tests; the later report correction uses only focused validation and a short required smoke. No new CI claim is made.

One repetition per stack cannot establish repeatability or production capacity. Raw per-client latency arrays were disabled by the preset; backend samples, detailed client distributions, minute/resource observations and the saved fixture are retained here. Thus client percentiles cannot be independently recomputed from raw arrays. The report opened successfully in Chromium without JavaScript errors. All three saved fixture fingerprints were checked against the fixture bytes.

Open report.html for interactive results and summary.json for consolidated evidence. Extract evidence.tar.gz for the saved fixture and per-trial report.json/backend.json under market_open-30-r1/. Generated databases and private process logs are excluded from this output directory. Original staging is retained.

## Clock-fix review and report correction

The latest fetched test branch was 52ae552, and tested fac3376 includes its phase-clock-v5-local-calibration implementation. The fix interpolates local offset drift; it does not guarantee usable calibration. It rejects the entire browser trial when any adjacent accepted probe bounds exceed 1 ms plus 200 ppm of elapsed time. Stable host diagnostics detect discontinuities, not slow slew: they cannot identify which clock moved.

Reanalysis of the retained probes finds 11 rejected intervals for Python (ending 715–735 s and 1675–1700 s) and five for .NET WS (790–810 s). Maximum bound separations were 9.827 ms and 7.914 ms, against approximately 2 ms allowances. SignalR had zero rejected intervals. These are episodes of excessive relative offset movement; the data do not establish an abrupt OS clock step, network failure, or browser defect. The roughly 47 ms whole-run range itself is not the rejection criterion. Thresholds remain unchanged and unavailable latency values have not been fabricated.

The previous presentation hid valid individual SignalR traces behind an all-three-stacks comparison gate. The corrected report keeps that gate on comparison bars, displays eligible individual minute traces and opening completion separately, adds a host-only lightweight T3 comparison, explains empty charts, removes unavailable current live-stat cards, and plots retained clock offsets with rejected-interval counts. Input summary.json and per-trial measurements are unchanged.

### Follow-up for Sol

1. Investigate clock mapping during the identified intervals with focused instrumentation distinguishing host wall-clock slew from Chromium monotonic behavior. Any interval-local recovery needs an explicit measurement revision, coverage reporting, signed observations, and tests for gaps/steps; do not merely raise the drift threshold to make this run pass.
2. Explain the .NET 231–233 ms actual poll cadence versus Python 103 ms before changing configured delay or comparing total latency. Instrument time outside query/apply and scheduled-versus-actual wake-up in a focused follow-up.
3. Preserve this single-repetition evidence separately from PR #13; do not infer repeatability or a technology winner. No long benchmark rerun was performed for the report correction.

Validation entry point: ` .venv/bin/python scripts/validate_market_report.py --root /tmp/new-validation-root` (approved toolchain and Chromium paths required). This regenerates the HTML, checks mixed-clock report rendering, verifies embedded hashes, and runs the repository-required extracted-bundle smoke. It never selects the 30-minute preset.

Validation completed: 19 unit tests, .NET failure classification, four parity fixtures, all three six-second smoke trials, mixed-calibration report rendering at desktop/tablet/mobile widths, and embedded source-hash verification passed. The first validation attempt stopped at an existing capitalization-only assertion; it ran no smoke workload. The final attempt passed. Hosted CI was not run.
