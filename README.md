# Matched-stack benchmark (test-only branch)

This branch contains only the independent synthetic comparison of Python/FastAPI WebSocket, .NET WebSocket, and .NET SignalR, with one shared React/AG Grid browser probe. The reference application remains on its own branches. No company data is included.

## Start here

1. First setup (requires uv): `python experiments/matched-stack/bootstrap.py --run smoke --install` (approved dependencies only).
2. Open the absolute output directory printed by the script.
3. After build/setup, change the TOML preset and run directly:
   `uv run --locked python experiments/matched-stack/run.py --config experiments/matched-stack/smoke.toml`.
   Use `benchmark.toml` for the 36-trial plan. uv manages the project-local `.venv`; no manual activation.
4. For calculation equivalence only: run `parity.py --output <new-directory>` after the .NET Release build.

Python dependencies have minimum versions in `pyproject.toml`; `uv sync` creates `uv.lock` on first approved resolution. Retain that lock and use `uv sync --locked` / `uv run --locked` for comparable repeated runs. Do not upgrade dependencies during a comparison. The initial lock is not pre-generated in this revision.

Read [benchmark README](experiments/matched-stack/README.md), [portable setup](experiments/matched-stack/BOOTSTRAP.md), and [code map](experiments/matched-stack/CODE_MAP.md).
