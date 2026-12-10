# Algo Monitoring

Independent educational real-time monitoring application with entirely fictional orders, instruments, clients and prices. No proprietary code, actual trading data or real company integration.

## Run the complete application

From the repository root, in three terminals:

```sh
# Terminal 1: install once; edit data-generator/config.yaml for each workload.
python -m pip install -r data-generator/requirements.txt
python data-generator/generator.py
# Terminal 2: default source is repository-root demo.db.
dotnet run --project backend/src/Api -- --urls http://127.0.0.1:5080
# Terminal 3: HTTP + SignalR frontend.
cd frontend
npm install
npm run dev
```

Requires Python 3.11+, .NET 10 SDK and Node 22.12+. Open the Vite URL in the terminal. Stop the backend and generator before each simulator reset. The default YAML safely replaces recognized disposable synthetic databases at the same path; unknown files and active WAL sidecars are refused. No backend path edits needed. Never use real source files. See [simulator instructions](data-generator/README.md) for all parameters and deterministic regression scenarios.

## Branch workflow

`main` is the stable reviewed baseline. Develop in `backend`, `frontend` or `data-simulator`, integrate through `integrated-testing`, and promote after full CI and review. Each branch contains the complete monorepo. See [Contributing](CONTRIBUTING.md).

## Architecture and development

- [Historical HTML design prototype](docs/frontend/algo-monitoring-v0.4.html) · [Architecture v0.4](docs/architecture/v0.4.md) · [Frontend](docs/frontend/v0.4.md)
- [Domain glossary](docs/domain/glossary.md) · [Contracts](contracts/README.md)
- [Generator](data-generator/README.md) · [Backend](backend/README.md) · [Frontend setup](frontend/README.md)
- [Coding agent instructions](AGENTS.md)

Schedule shortfall compares cumulative due expected quantity with gross generated WorkOrder quantity. Neither proves market release or fills. This is an unauthenticated localhost-only demonstration. No production deployment, order actions, real connectivity or latency claims.
