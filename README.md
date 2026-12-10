# Algo Monitoring

Independent, educational real-time monitoring demo with entirely fictional orders, instruments, clients and prices. No proprietary code, actual trading data or real company integration.

## Start the standalone frontend

```sh
cd frontend
npm install
npm run dev
```

## Run the full independent demo

From the repository root, in three terminals:

```sh
# Terminal 1: creates a new database; refuses to overwrite existing paths.
python data-generator/generator.py --db demo.db --mode stream --speed 120
# Terminal 2: read-only backend (use an absolute DB path).
dotnet run --project backend/src/Api -- --urls http://127.0.0.1:5080 --DataSource:Sqlite:DatabasePath "$(pwd)/demo.db"
# Terminal 3: browser with real local HTTP + SignalR transport.
cd frontend
npm install
VITE_MONITOR_MODE=live npm run dev
```

Requires Python 3.11+, .NET 10 SDK and Node 22.12+. PowerShell: set `$env:VITE_MONITOR_MODE="live"` before running npm, and use `"$PWD/demo.db"` for the database path. Open the Vite URL printed in the terminal. Mock mode is the default when the environment variable is absent.

## Branch workflow

`main` is the stable reviewed baseline. Develop in `backend`, `frontend` or `data-simulator`, integrate through `integrated-testing`, and promote after full CI and review. Each branch contains the complete monorepo. See [Contributing](CONTRIBUTING.md) for the workflow.

## Architecture and development
- [HTML design prototype v0.4](docs/frontend/algo-monitoring-v0.4.html) — download and open locally.
- [Architecture v0.4](docs/architecture/v0.4.md) · [Frontend](docs/frontend/v0.4.md) · [Domain glossary](docs/domain/glossary.md) · [Contracts](contracts/README.md)
- [Generator](data-generator/README.md) · [Backend](backend/README.md) · [Frontend setup](frontend/README.md)
- [Contributing](CONTRIBUTING.md) · [Coding agent instructions](AGENTS.md)

This is an unauthenticated localhost-only demonstration. Gross generated quantity is not filled quantity; reference price and schedule rules are provisional. No production deployment, order actions, real connectivity or latency claims.
