# Frontend

Run `npm test`, `npm run build` and `npm run dev` from frontend. The Vite proxy expects the existing development backend on localhost port 5000.

- app owns navigation and theme selection.
- features/orders owns the blotter, toolbar, columns, order models.
- infrastructure owns the REST snapshot and SignalR recovery.
- components and formatting contain reusable presentation code.
- styles separates shared defaults and order desk rules.
- tests follows the source folders. Both Vite and TypeScript resolve @/ to src/.
