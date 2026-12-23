export type OrderRow = {
  serverId: number;
  targetId: number;
  tradingDate: string;
  sourceTime: string;
  state: string;
};
export const orderKey = (row: OrderRow) => row.serverId + ":" + row.targetId;

export function splitChanges(
  rows: OrderRow[],
  exists: (key: string) => boolean,
) {
  const add: OrderRow[] = [];
  const update: OrderRow[] = [];
  for (const row of rows) {
    if (exists(orderKey(row))) update.push(row);
    else add.push(row);
  }
  return { add, update };
}

export type DeskRow = OrderRow & {
  symbol?: string;
  side?: string;
  strategy?: string;
  client?: string;
  market?: string;
  filledPct?: number;
};
