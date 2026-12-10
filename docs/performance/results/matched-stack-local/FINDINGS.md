# Measured findings

Primary matrix: 72/72 completed; 67 passed; 5 failed; 0 incomplete.

The tables show median [minimum–maximum] across eligible complete passing three-stack groups (up to three seeds). Failed groups remain in the evidence and paired-memory audit; they are excluded from comparison summaries. These are trial-level summaries, not confidence intervals. Consult analysis.json for all stage quantiles, counts and paired memory differences.

| Workload | Sessions | Stack | Peak RSS MiB | CPU % of one core | T2 P95 ms | T3 P95 ms | E2E P95 ms |
|---|---:|---|---:|---:|---:|---:|---:|
| normal | 20 | python-ws | 51.465 [51.380–51.550] | 3.420 [3.360–3.480] | 0.133 [0.132–0.134] | 4.218 [4.138–4.298] | 101.825 [101.534–102.115] |
| normal | 20 | dotnet-ws | 127.875 [126.950–128.800] | 7.955 [7.840–8.070] | 0.110 [0.107–0.113] | 2.682 [2.604–2.760] | 101.025 [100.821–101.230] |
| normal | 20 | dotnet-signalr | 132.250 [131.390–133.110] | 9.170 [8.910–9.430] | 0.108 [0.108–0.109] | 2.852 [2.799–2.905] | 100.881 [100.654–101.108] |
| normal | 30 | python-ws | 52.230 [52.020–52.310] | 4.240 [4.230–4.490] | 0.133 [0.131–0.136] | 5.299 [5.268–22.777] | 102.293 [102.057–105.398] |
| normal | 30 | dotnet-ws | 130.580 [130.440–130.770] | 8.620 [8.520–9.070] | 0.109 [0.108–0.117] | 3.501 [3.451–11.109] | 100.415 [99.853–109.530] |
| normal | 30 | dotnet-signalr | 131.580 [130.920–132.920] | 10.400 [10.280–10.490] | 0.109 [0.107–0.118] | 3.769 [3.765–3.827] | 100.719 [100.287–100.785] |
| high | 20 | python-ws | 53.190 [53.090–53.270] | 3.680 [3.530–3.680] | 0.192 [0.189–0.195] | 4.346 [4.224–4.376] | 102.568 [102.400–102.775] |
| high | 20 | dotnet-ws | 132.270 [131.530–132.380] | 7.260 [7.260–7.310] | 0.134 [0.134–0.136] | 2.759 [2.678–2.812] | 101.459 [101.324–101.794] |
| high | 20 | dotnet-signalr | 134.950 [131.060–135.770] | 8.530 [8.120–9.530] | 0.137 [0.132–0.139] | 2.941 [2.904–2.945] | 101.257 [101.199–101.391] |
| high | 30 | python-ws | 53.855 [53.550–54.160] | 4.470 [4.390–4.550] | 0.194 [0.192–0.195] | 5.245 [5.224–5.266] | 103.350 [102.988–103.712] |
| high | 30 | dotnet-ws | 130.780 [129.720–131.840] | 9.140 [8.870–9.410] | 0.133 [0.129–0.136] | 16.286 [3.546–29.026] | 110.344 [100.892–119.796] |
| high | 30 | dotnet-signalr | 133.505 [133.280–133.730] | 10.495 [10.420–10.570] | 0.132 [0.129–0.134] | 3.908 [3.829–3.986] | 101.819 [101.238–102.400] |
| peak | 20 | python-ws | 57.800 [57.580–58.020] | 3.910 [3.790–4.030] | 0.351 [0.350–0.353] | 4.447 [4.435–4.459] | 102.327 [101.979–102.675] |
| peak | 20 | dotnet-ws | 138.550 [137.520–139.580] | 7.225 [7.090–7.360] | 0.188 [0.187–0.189] | 2.827 [2.768–2.886] | 101.504 [101.425–101.583] |
| peak | 20 | dotnet-signalr | 140.670 [138.280–143.060] | 8.900 [8.510–9.290] | 0.188 [0.186–0.189] | 2.952 [2.952–2.953] | 86.052 [70.469–101.634] |
| peak | 30 | python-ws | 58.205 [58.000–58.410] | 4.615 [4.520–4.710] | 0.352 [0.351–0.354] | 5.473 [5.459–5.487] | 102.901 [102.777–103.025] |
| peak | 30 | dotnet-ws | 139.695 [137.690–141.700] | 8.665 [8.070–9.260] | 0.188 [0.184–0.191] | 3.705 [3.622–3.788] | 100.918 [100.708–101.128] |
| peak | 30 | dotnet-signalr | 141.090 [141.060–141.120] | 10.020 [9.670–10.370] | 0.181 [0.179–0.183] | 3.935 [3.837–4.033] | 100.811 [100.487–101.135] |
| burst | 20 | python-ws | 61.610 [61.420–61.800] | 4.205 [4.140–4.270] | 0.526 [0.524–0.529] | 4.503 [4.475–4.532] | 102.252 [101.146–103.359] |
| burst | 20 | dotnet-ws | 143.240 [142.310–144.170] | 7.410 [6.990–7.830] | 0.249 [0.244–0.254] | 2.958 [2.891–3.026] | 101.623 [101.376–101.870] |
| burst | 20 | dotnet-signalr | 147.665 [147.500–147.830] | 8.795 [8.310–9.280] | 0.257 [0.252–0.261] | 3.057 [3.037–3.077] | 101.349 [101.248–101.450] |
| burst | 30 | python-ws | 61.610 [61.500–61.700] | 4.930 [4.910–4.950] | 0.540 [0.530–0.550] | 5.710 [5.545–5.812] | 102.728 [102.159–103.362] |
| burst | 30 | dotnet-ws | 143.050 [142.160–143.580] | 8.510 [8.360–9.240] | 0.245 [0.236–0.251] | 3.793 [3.771–3.845] | 100.851 [72.801–101.456] |
| burst | 30 | dotnet-signalr | 146.170 [145.700–149.120] | 10.420 [9.930–10.820] | 0.251 [0.248–0.255] | 4.090 [3.997–4.123] | 100.921 [100.804–100.994] |

Python peak sampled RSS was below both .NET configurations in 24/24 matched workload/session/seed groups.

The independent post-processing audit recalculated client and backend percentiles from retained raw samples and verified saved fixture fingerprints, client counts and poll cohorts. See analysis.json for the machine-readable audit.

## Interpretation and failures

All 72 primary trials completed: 67 passed and five failed. All five failed trials were Python: normal/20/43, high/30/43, peak/20/42, peak/30/42 and burst/20/44. They recorded respectively 1, 1, 2, 1 and 1 backend failures. Every trial had zero missing measured children, revision gaps, intermediate row mismatches and alert mismatches, with correct final state. The backend counter spans shutdown and lacks timestamped exception details. A teardown race is plausible but unproven; these trials remain failed and their whole matched groups are excluded from comparison summaries. There are 19 eligible passing groups.

Across all observations, Python peak sampled RSS was 51.38–61.80 MiB, native .NET 126.95–144.17 MiB, and SignalR 130.92–149.12 MiB. Python was lower in all 24 matched groups, including the five failed groups as explicitly labelled descriptive observations. Pre-client RSS was already about 48 MiB for Python versus 102–103 MiB for .NET. This supports a substantial runtime/hosting baseline contribution, but does not isolate object layout, GC or connection costs. RSS includes resident shared pages and retained instrumentation, not just private language heaps.

Browser offset changes reached 32.842 ms. These changes exceed many apparent between-stack latency differences. Unadjusted browser cross-process timings should not determine a winner. T4 and local calculation timers use monotonic clocks, but polling phase, instrumentation and shared-host resource contention remain. Three repetitions cannot establish robust tail confidence intervals, especially for sparse alert samples. No overall technology recommendation is justified from this run alone.

No 50 ms experiment was run: failure attribution and clock controls are higher-priority follow-ups. Sol should add timestamped, phase-specific failure reporting and strengthen clock validity reporting before targeted reruns. Do not repeat the entire validation suite unless affected code changes justify it.

## Evidence

Download report.html and open locally for interactive filters. summary.json contains consolidated results; parity-report.json contains the four passing parity cases. analysis.json independently verifies fixture hashes and raw latency percentiles and reports sample populations. The evidence/ archives retain saved fixtures, per-trial reports, backend samples and compressed client latency arrays for the primary matrix and both smoke attempts. evidence-manifest.json supplies SHA-256 fingerprints and archive inventories. No databases, credentials, machine paths or process logs are published. Raw live payload streams were not retained; semantic revalidation beyond the recorded checks requires replay.
