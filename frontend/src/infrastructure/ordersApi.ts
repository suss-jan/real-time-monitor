import { orderKey, type OrderRow } from "@/features/orders/orderModels";

export function parseOrders(data: unknown): OrderRow[] {
  if (!Array.isArray(data)) throw Error("Expected orders");
  const keys = new Set<string>();
  for (const row of data) {
    if (
      !row ||
      !Number.isInteger(row.serverId) ||
      !Number.isInteger(row.targetId) ||
      typeof row.tradingDate !== "string" ||
      typeof row.sourceTime !== "string" ||
      typeof row.state !== "string" ||
      keys.has(orderKey(row))
    )
      throw Error("Invalid order snapshot");
    keys.add(orderKey(row));
  }
  return data;
}

export async function fetchOrders(): Promise<OrderRow[]> {
  const response = await fetch("/api/orders", {
    cache: "no-store",
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new Error("Orders HTTP " + response.status);
  return parseOrders(await response.json());
}
