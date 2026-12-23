import type { ColDef } from "ag-grid-community";
import { ProgressBar } from "@/components/ProgressBar";
import type { DeskRow } from "./orderModels";
export function columns(advanced: boolean, sample: boolean): ColDef<DeskRow>[] {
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
      cellRenderer: ProgressBar,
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
