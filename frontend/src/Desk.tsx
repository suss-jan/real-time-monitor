import { useEffect, useMemo, useRef, useState } from "react";
import { AgGridReact } from "ag-grid-react";
import {
  themeQuartz,
  colorSchemeDark,
  type ColDef,
  type GridApi,
} from "ag-grid-community";
import { orderKey, splitChanges } from "./orderModels";
import { connectOrders, type PollHealth, type Status } from "./liveOrders";
import { sampleRows, type DeskRow } from "./deskRows";
import "./desk.css";

const base = themeQuartz.withParams({
  accentColor: "#528cf6",
  fontFamily: "Inter, Segoe UI, Arial, sans-serif",
  rowHeight: 35,
  headerHeight: 36,
  fontSize: 13,
  wrapperBorderRadius: 6,
});
const dark = base.withPart(colorSchemeDark).withParams({
  backgroundColor: "#111621",
  foregroundColor: "#e2e9f3",
  headerBackgroundColor: "#1d2534",
  headerTextColor: "#abbad0",
  borderColor: "#293243",
  oddRowBackgroundColor: "#141b27",
  rowHoverColor: "#243147",
});
const defaults = {
  flex: 1,
  minWidth: 96,
  filter: true,
  enableCellChangeFlash: true,
};

function Fill({ value }: { value?: number }) {
  if (value == null || !Number.isFinite(value)) return null;
  return (
    <div className="fill">
      <progress max={100} value={value} />
      {value.toFixed(1)}%
    </div>
  );
}

function columns(advanced: boolean, sample: boolean): ColDef<DeskRow>[] {
  const identity: ColDef<DeskRow>[] = [
    { field: "targetId", headerName: "Order ID", sort: "asc", minWidth: 110 },
    {
      field: "state",
      minWidth: 130,
      cellRenderer: ({ value }: { value: string }) =>
        value && (
          <span className="pill" data-state={value}>
            {value}
          </span>
        ),
    },
  ];
  const details: ColDef<DeskRow>[] = [
    { field: "symbol" },
    {
      field: "side",
      cellClass: (p) =>
        p.value === "Buy" ? "buy" : p.value === "Sell" ? "sell" : "",
    },
    { field: "strategy" },
    { field: "market" },
    { field: "client", minWidth: 160, flex: 1.5 },
    {
      field: "filledPct",
      headerName: "Filled",
      cellRenderer: Fill,
      minWidth: 165,
      flex: 1.5,
    },
  ];
  const metadata: ColDef<DeskRow>[] = [
    { field: "serverId", headerName: "Server ID" },
    { field: "tradingDate", minWidth: 135 },
    { field: "sourceTime", minWidth: 135 },
  ];
  return [
    ...identity,
    ...(sample || advanced ? details : []),
    ...(!sample || advanced ? metadata : []),
  ];
}

function Blotter({ sample, light }: { sample: boolean; light: boolean }) {
  const [grid, setGrid] = useState<GridApi<DeskRow>>();
  const [status, setStatus] = useState<Status>("Connecting");
  const [health, setHealth] = useState<PollHealth>("Checking");
  const [stamp, setStamp] = useState("");
  const [count, setCount] = useState(0);
  const [visible, setVisible] = useState(0);
  const [query, setQuery] = useState("");
  const [advanced, setAdvanced] = useState(false);
  const [state, setState] = useState("");
  const defs = useMemo(() => columns(advanced, sample), [advanced, sample]);
  const feed = useRef<ReturnType<typeof connectOrders> | null>(null);
  const loading = status === "Loading" || status === "Connecting";

  // Sample and live grids have distinct lifetimes. No sample rows enter the live store.
  useEffect(() => {
    if (!grid) return;
    if (sample) {
      const rows = sampleRows();
      grid.setGridOption("rowData", rows);
      setCount(rows.length);
      return;
    }
    const connection = connectOrders(
      (rows, replace) => {
        if (grid.isDestroyed()) return;
        if (replace) {
          grid.setGridOption("rowData", rows);
          setCount(rows.length);
        } else {
          const changes = splitChanges(rows, (key) => !!grid.getRowNode(key));
          grid.applyTransaction(changes);
          setCount((n) => n + changes.add.length);
        }
        setStamp(new Date().toLocaleTimeString());
      },
      setStatus,
      undefined,
      setHealth,
    );
    feed.current = connection;
    return () => {
      connection.close();
      feed.current = null;
    };
  }, [grid, sample]);

  useEffect(() => {
    grid?.onFilterChanged();
  }, [state, grid]);
  const stale = !sample && (status !== "Live" || health === "Stale");
  return (
    <main>
      <div className="toolbar">
        <h1>Orders</h1>
        <span role="status" className={sample ? "demo" : stale ? "warn" : "ok"}>
          {sample ? "Sample" : status} · {count} orders
        </span>
        <div className="push" />
        <input
          type="search"
          placeholder="Search orders…"
          aria-label="Search orders"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          aria-label="State"
          value={state}
          onChange={(e) => setState(e.target.value)}
        >
          <option value="">All states</option>
          {["New", "Working", "Filled", "Cancelled", "Rejected"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <label>
          <input
            type="checkbox"
            checked={advanced}
            onChange={(e) => setAdvanced(e.target.checked)}
          />{" "}
          Advanced
        </label>
        {!sample && (
          <button
            disabled={loading}
            onClick={() => void feed.current?.refresh()}
          >
            ↻ Refresh
          </button>
        )}
      </div>
      {sample && (
        <aside>
          Sample data only · Live updates paused. Return to Live orders to
          reload the current snapshot.
        </aside>
      )}
      {!sample && advanced && (
        <aside>
          Additional columns stay blank until the source supplies them.
        </aside>
      )}
      {stale && (!loading || stamp) && (
        <aside role="alert">
          Live updates unavailable. Displayed orders may be stale.
        </aside>
      )}
      <div className="book">
        <AgGridReact<DeskRow>
          theme={light ? base : dark}
          columnDefs={defs}
          defaultColDef={defaults}
          onGridReady={(e) => setGrid(e.api)}
          getRowId={(p) => orderKey(p.data)}
          onModelUpdated={(e) => setVisible(e.api.getDisplayedRowCount())}
          isExternalFilterPresent={() => !!state}
          doesExternalFilterPass={(n) => n.data?.state === state}
          quickFilterText={query}
          loading={!sample && loading && !stamp}
          overlayNoRowsTemplate="No orders received"
        />
      </div>
      <footer>
        <span>
          {visible} of {count} orders shown
        </span>
        <div className="push" />
        {!sample && (
          <>
            <span>Poll signal · {health}</span>
            <span>Last update {stamp || "—"}</span>
          </>
        )}
      </footer>
    </main>
  );
}

export function Desk() {
  const [sample, setSample] = useState(false);
  const [light, setLight] = useState(false);
  return (
    <div className={light ? "desk light" : "desk"}>
      <nav>
        <b>
          <i>▥</i> AlgoMonitor
        </b>
        <button aria-pressed={!sample} onClick={() => setSample(false)}>
          Live orders
        </button>
        <button aria-pressed={sample} onClick={() => setSample(true)}>
          Sample layout
        </button>
        <div className="push" />
        <button onClick={() => setLight(!light)}>
          {light ? "☾ Dark" : "☼ Light"}
        </button>
      </nav>
      <Blotter key={String(sample)} sample={sample} light={light} />
    </div>
  );
}
