#!/usr/bin/env bash
# Run from the repository root. Requires prepared native runtimes/dependencies.
# Existing output is never overwritten; do not run alongside the active matrix.
set -euo pipefail
out="${1:?Usage: run_all.sh NEW_OUTPUT_DIRECTORY}"
if [[ -e "$out" ]]; then echo "Output exists; inspect it instead of rerunning: $out" >&2; exit 2; fi
export DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE=false
export DOTNET_CLI_TELEMETRY_OPTOUT=1
mkdir -p "$out"
exec > >(tee "$out/validation.log") 2>&1
bash experiments/matched-stack/build.sh
uv run --no-sync python -m unittest discover -s data-generator -p 'test_*.py'
uv run --no-sync python -m unittest discover -s experiments/matched-stack -p 'test_*.py'
uv run --no-sync python experiments/matched-stack/parity.py --output "$out/parity"
uv run --no-sync python experiments/matched-stack/run.py --profiles peak --sessions 30 --repetitions 1 --warmup 3 --seconds 6 --browsers 1 --raw-samples --parity-report "$out/parity/parity-report.json" --output "$out/smoke"
uv run --no-sync python experiments/matched-stack/check_report.py "$out/smoke/report.html"
uv run --no-sync python experiments/matched-stack/run.py --profiles normal high peak burst --sessions 20 30 --repetitions 3 --seed 42 --warmup 20 --seconds 60 --recovery 60 --poll-ms 100 --browsers 1 --raw-samples --parity-report "$out/parity/parity-report.json" --output "$out/primary"
