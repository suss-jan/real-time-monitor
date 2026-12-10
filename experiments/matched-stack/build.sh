#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
dotnet build experiments/matched-stack/dotnet/Matched.csproj -c Release
cd frontend
if [[ -f package-lock.json ]]; then npm ci; else npm install --no-audit --no-fund; fi
./node_modules/.bin/vite build benchmarks/matched --outDir "$ROOT/experiments/matched-stack/ui-dist" --emptyOutDir
