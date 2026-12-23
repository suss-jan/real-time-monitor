import { useEffect, useMemo, useRef, useState } from "react";
import { AgGridReact } from "ag-grid-react";
import { themeQuartz, colorSchemeDark, type GridApi } from "ag-grid-community";
import { orderKey, splitChanges, type OrderRow } from "./orderModels";
import {
  connectOrders,
  type PollHealth,
  type Status,
} from "@/infrastructure/liveOrders";

import { sampleRows } from "./sampleOrders";
import { columns } from "./OrderColumns";
import { OrderToolbar } from "./OrderToolbar";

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

export function OrderBlotter({
  sample,
  light,
}: {
  sample: boolean;
  light: boolean;
}) {
  const [grid, setGrid] = useState<GridApi<OrderRow>>();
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
      <OrderToolbar
        sample={sample}
        status={status}
        count={count}
        stale={stale}
        loading={loading}
        query={query}
        setQuery={setQuery}
        state={state}
        setState={setState}
        advanced={advanced}
        setAdvanced={setAdvanced}
        refresh={() => void feed.current?.refresh()}
      />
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
        <AgGridReact<OrderRow>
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
