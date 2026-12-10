# Algo Monitoring frontend

React + TypeScript + Vite + AG Grid Community. Independent educational application for fictional source records only. Node 22.12+.

## Start
Start the separate Python data generator and .NET backend using the [root README](../README.md). Then from this directory:

```sh
npm install
npm run dev
```

The frontend always connects to HTTP and SignalR via Vite's localhost:5080 proxy. No environment mode flag, in-browser simulator, local alert calculations or synthetic fallback. Without a backend it displays a waiting/connection state; if an established feed becomes stale, the last received snapshot remains clearly labelled stale. Rule thresholds are backend-owned.

## Checks
```sh
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

The frontend-only browser check exercises unavailable-backend behaviour. Unit tests use explicit test-only contract fixtures, not a second rules engine. Run `npm run test:e2e:live` with a fresh 24-target streaming simulator and backend running; integrated-testing CI starts both. See [historical visual prototype](../docs/frontend/algo-monitoring-v0.4.html) and [contract](../contracts/README.md). The HTML prototype remains versioned but is not shipped or used by React. Dependency locking and security review remain outstanding. Never connect this application to a real system.
