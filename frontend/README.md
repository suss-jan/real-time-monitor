# Order Monitor frontend

Independent synthetic demo, React + TypeScript + Vite + AG Grid Community. No company data, real prices, or trading connectivity. Node 22.12+.

```sh
npm install
npm run dev
npm run typecheck
npm test
npm run build
```

Run browser tests after installing Chromium: `npx playwright install chromium && npm run test:e2e`. The lockfile must be generated and reviewed before CI switches to npm ci. Package versions are initial pins, not a verified security baseline. See the versioned [prototype](../docs/frontend/order-monitor-v0.3.html) and [contracts](../contracts/README.md).

The mock transport is the source of demo calculations, not React components. The transport contract is shared with the future backend. Do not send real order data to this application.
