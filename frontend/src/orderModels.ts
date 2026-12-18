export type OrderRow = {
  serverId: number;
  targetId: number;
  tradingDate: string;
  sourceTime: string;
  state: string;
};
export const orderKey = (row: OrderRow) => row.serverId + ":" + row.targetId;
