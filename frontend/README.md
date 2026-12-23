# Frontend

Run `npm test`, `npm run build` and `npm run dev` from frontend. The Vite proxy expects the existing development backend on localhost port 5000.

- app owns navigation and theme selection.
- features/orders owns the blotter, toolbar, columns, models and sample rows.
- infrastructure owns the REST snapshot and SignalR recovery.
- components and formatting contain reusable presentation code.
- styles separates shared defaults and order desk rules.
- tests follows the source folders. Both Vite and TypeScript resolve @/ to src/.

## Updating an older local checkout by copy and paste

A checkout of this commit already includes the new layout. For the earlier flat frontend only, copy organize_frontend.py to the repository root. Stop Vite and commit local work first. From the root run:

```bash
python organize_frontend.py
python organize_frontend.py --apply
cd frontend
npm test
npm run build
```

The offline script supports the published original and Desk layouts. It preserves local connection settings and networking code, updating their order model imports. Review the preview for unexpected paths. It refuses unrecognised changes to files it replaces. Extra custom files may need their imports adjusted manually. Keep .frontend-backup local. Run `python organize_frontend.py --rollback` from the root to restore the original files before further editing.

The older root bootstrap_monitor.py embeds the previous frontend. Do not rerun it on a reorganised checkout.
