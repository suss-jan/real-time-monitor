import { useEffect, useState } from "react";
import { AgGridReact } from "ag-grid-react";
import { themeQuartz, type ColDef } from "ag-grid-community";
import { orderKey, type OrderRow } from "./orderModels";
import { fetchOrders } from "./ordersApi";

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
  const [rows, setRows] = useState<OrderRow[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [stamp, setStamp] = useState("");
  async function refresh() {
    setLoading(true);
    setError(false);
    try {
      setRows(await fetchOrders());
      setStamp(new Date().toLocaleTimeString());
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  return (
    <>
      <main>
        <section>
          <div>
            <h1>Order blotter</h1>
            <div role="status">
              {stamp
                ? rows.length + " orders · Last refresh " + stamp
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
          <button disabled={loading} onClick={refresh}>
            {loading ? "Loading…" : "↻  Refresh"}
          </button>
        </section>
        {error && (
          <p role="alert">
            Refresh failed. {stamp ? "Showing the previous snapshot. " : ""}
            Check the backend and retry.
          </p>
        )}
        <div className="grid">
          <AgGridReact<OrderRow>
            theme={theme}
            rowData={rows}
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
