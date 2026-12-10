# Algo Monitoring

Independent educational real-time monitoring application with entirely fictional orders, instruments, clients and prices. No proprietary code, actual trading data or real company integration.

## Run the complete application

From the repository root:

```sh
uv run python run.py setup   # first time: install dependencies and build
uv run python run.py         # start all three components
```

Open http://127.0.0.1:5173. Ctrl+C stops the stack in reverse order. The launcher waits for the simulator and backend readiness, uses the default database path, and writes component logs to .run-logs/. Edit data-generator/config.yaml for workload; set duration_seconds: 0 for continuous runs. For finite runs the launcher stops the stack when the generator finishes. Stop other processes using ports 5080/5173 before launching. Requires uv and Python 3.11+, .NET 10 SDK and Node 22.12+. See [simulator instructions](data-generator/README.md) for reset safeguards. A forced shutdown may leave a simulator lock; inspect it before removal.

## Offline source integrity check

The launcher checks `manifest.json` before starting, building or testing.
You can verify manually copied source without network access or Git:

```sh
python run.py verify
python run.py verify --strict
uv run --locked python run.py --skip-verify
```

The last command explicitly bypasses the preflight for intentional local source changes.
Missing or unexpected runtime-relevant files block launch; differing existing source or local configuration produces warnings. Docs and test files are not needed to start; strict mode checks the full repository. Start builds the API project, not the test solution. See [verification guide](docs/verification/README.md)
and [changelog](CHANGELOG.md).

## Benchmarks

```sh
uv run python run.py test
uv run python run.py benchmark smoke
uv run python run.py benchmark standard
uv run python run.py benchmark stress
uv run python run.py microbenchmark
```

See [benchmark setup and interpretation](docs/performance/README.md). The benchmark uses isolated database files and writes local reports under benchmark-results/. No production latency claims. See the permanent [performance decision log](docs/performance/PERFORMANCE.md). Python and uv are development-only tools; no production runtime dependency.

## Branch workflow

`main` is the stable reviewed baseline. Develop in `backend`, `frontend` or `data-simulator`, integrate through `integrated-testing`, and promote after full CI and review. Each branch contains the complete monorepo. See [Contributing](CONTRIBUTING.md).

## Architecture and development

- [Historical HTML design prototype](docs/frontend/algo-monitoring-v0.4.html) · [Architecture v0.4](docs/architecture/v0.4.md) · [Frontend](docs/frontend/v0.4.md)
- [Domain glossary](docs/domain/glossary.md) · [Contracts](contracts/README.md)
- [Generator](data-generator/README.md) · [Backend](backend/README.md) · [Frontend setup](frontend/README.md)
- [Coding agent instructions](AGENTS.md)

Schedule shortfall compares cumulative due expected quantity with gross generated WorkOrder quantity. Neither proves market release or fills. This is an unauthenticated localhost-only demonstration. No production deployment, order actions, real connectivity or latency claims.
