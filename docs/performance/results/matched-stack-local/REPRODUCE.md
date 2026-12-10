# Local environment and reproduction

The authoritative machine/runtime settings are in [environment.json](environment.json). The experiment uses native ARM64 runtimes on macOS, Release .NET builds and a production Vite bundle. This machine had AC power and sleep was inhibited. Other user applications were not terminated; this is not an exclusive or thermally controlled laboratory host. No unrelated builds ran during the primary benchmark.

## Preparation

Check out the `tested_commit` in environment.json (or the results branch, whose later commits contain documentation/evidence only). Install native Python 3.11, .NET SDK 10.0.405 and Node 22.23.1. Use the root uv environment. Ensure loopback ports 5080 and 5188 are free.

```sh
uv sync --python python3.11
uv pip install --python .venv/bin/python -r experiments/matched-stack/requirements-local.lock
uv run --no-sync python -m playwright install chromium
bash experiments/matched-stack/build.sh
uv run --no-sync python -m unittest discover -s data-generator -p 'test_*.py'
uv run --no-sync python -m unittest discover -s experiments/matched-stack -p 'test_*.py'
uv run --no-sync python experiments/matched-stack/parity.py --output benchmark-results/reproduction-parity
```

The build uses the committed frontend package lock. `uv run --no-sync` preserves the additional pinned benchmark dependencies installed into the single root environment. If runtimes or browser files are installed into custom directories, put .NET on PATH and set PLAYWRIGHT_BROWSERS_PATH consistently for installation and execution. Do not use an x86 runtime under translation. The Python SQLite library was 3.53.4 and the .NET bundled native SQLite was 3.53.3; matching these is part of exact reproduction.

## Smoke and primary execution

The local macOS host stalled in configuration file-watcher initialization with the default .NET configuration reload. Disable this unused feature for both .NET transports. The initial failed smoke evidence remains separate from the successful rerun and primary evaluation.

```sh
export DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE=false
export DOTNET_CLI_TELEMETRY_OPTOUT=1
uv run --no-sync python experiments/matched-stack/run.py \
  --profiles peak --sessions 30 --repetitions 1 --warmup 3 --seconds 6 \
  --browsers 1 --raw-samples \
  --parity-report benchmark-results/reproduction-parity/parity-report.json \
  --output benchmark-results/reproduction-smoke
uv run --no-sync python experiments/matched-stack/check_report.py \
  benchmark-results/reproduction-smoke/report.html
caffeinate -i uv run --no-sync python experiments/matched-stack/run.py \
  --profiles normal high peak burst --sessions 20 30 --repetitions 3 \
  --seed 42 --warmup 20 --seconds 60 --recovery 60 --poll-ms 100 --browsers 1 \
  --raw-samples --parity-report benchmark-results/reproduction-parity/parity-report.json \
  --output benchmark-results/reproduction-primary
```

Use fresh output names; the runner rejects existing directories. `caffeinate` is macOS-specific. No `--monitor` is used. Basic backend metrics, CPU boundaries and 200 ms RSS sampling remain enabled. Do not compare a diagnostics-enabled rerun directly with these primary timings. Do not run multiple benchmark matrices concurrently.

## Evidence interpretation

`report.html` is standalone: download and open locally; it has no remote scripts. Select workload, sessions, seed and percentile. Its bars include only complete passing three-stack groups sharing fixture identity. The summary, trial reports and raw arrays retain the actual observations; failures are not performance wins. Parity timing is a single warmed replay and should not be used as a formal microbenchmark.

The Python and .NET engines have the same business scope. Cross-process clock error, polling phase, coalesced DOM revisions, sparse alert samples, client contention and GC/allocator behavior remain limitations. Consult [REVIEW.md](REVIEW.md) before interpreting small differences. For production decisions, repeat on a dedicated host, use separate load-driver resources and longer runs, and test the full application.
