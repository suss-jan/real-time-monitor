import { useEffect, useState, useRef } from "react";
import { AgGridReact } from "ag-grid-react";
import { themeQuartz, type GridApi, type ColDef } from "ag-grid-community";
import { orderKey, splitChanges, type OrderRow } from "./orderModels";
import { connectOrders, type Status } from "./liveOrders";

const theme = themeQuartz.withParams({
  accentColor: "#126556",
  headerBackgroundColor: "#eef3f5",
  fontFamily: "Arial",
  fontSize: 14,
  rowHeight: 39,
});
const columns: ColDef<OrderRow>[] = [
  { field: "serverId", headerName: "Server ID" },
  { field: "targetId", headerName: "Target ID", sort: "asc" },
  { field: "tradingDate" },
  { field: "sourceTime" },
  {
    field: "state",
    cellRenderer: ({ value }: { value: string }) =>
      value && (
        <span className="tag" data-state={value}>
          {value}
        </span>
      ),
  },
];
const defaults = { flex: 1, minWidth: 140, filter: true };
export function OrderBlotter() {
  const [grid, setGrid] = useState<GridApi<OrderRow>>();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<Status>("Connecting");
  const [count, setCount] = useState(0);
  const [stamp, setStamp] = useState("");
  const feed = useRef<ReturnType<typeof connectOrders> | null>(null);
  const loading = status === "Connecting" || status === "Loading";
  const error = status === "Failed" || status === "Disconnected";

  // Start one connection per grid so incoming orders always have a destination.
  useEffect(() => {
    if (!grid) return;
    const connection = connectOrders((rows, replace) => {
      if (grid.isDestroyed()) return;
      if (replace) {
        // A snapshot replaces the entire grid, including rows removed at the source.
        grid.setGridOption("rowData", rows);
        setCount(rows.length);
      } else {
        // Use the composite key to distinguish new orders from updates.
        const changes = splitChanges(rows, (key) => !!grid.getRowNode(key));
        grid.applyTransaction(changes);

        // Only newly added rows increase the total, even when a filter is active.
        setCount((n) => n + changes.add.length);
      }
      setStamp(new Date().toLocaleTimeString());
    }, setStatus);
    feed.current = connection;

    // Stop the old connection when React unmounts or replaces this grid.
    return () => {
      feed.current = null;
      connection.close();
    };
  }, [grid]);
  return (
    <>
      <main>
        <section>
          <div>
            <h1>Order blotter</h1>
            <div role="status">
              {status} ·{" "}
              {stamp
                ? count + " orders · Last update " + stamp
                : loading
                  ? "Requesting orders…"
                  : "No snapshot received"}
            </div>
          </div>
          <input
            type="search"
            aria-label="Search orders"
            placeholder="Search orders"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button
            disabled={loading}
            onClick={() => void feed.current?.refresh()}
          >
            {loading ? "Loading…" : "↻  Refresh"}
          </button>
        </section>
        {error && (
          <p role="alert">
            Live updates unavailable.{" "}
            {stamp ? "Displayed orders may be stale. " : ""}
            Check the backend and retry.
          </p>
        )}
        <div className="grid">
          <AgGridReact<OrderRow>
            theme={theme}
            onGridReady={({ api }) => setGrid(api)}
            getRowId={({ data }) => orderKey(data)}
            columnDefs={columns}
            defaultColDef={defaults}
            quickFilterText={query}
            loading={loading && !stamp}
            overlayNoRowsTemplate={
              error ? "Snapshot unavailable" : "No orders received"
            }
          />
        </div>
      </main>
    </>
  );
}
