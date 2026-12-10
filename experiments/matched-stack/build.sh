#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
dotnet build experiments/matched-stack/dotnet/Matched.csproj -c Release
cd frontend
npm ci
./node_modules/.bin/vite build benchmarks/matched --outDir "$ROOT/experiments/matched-stack/ui-dist" --emptyOutDir
