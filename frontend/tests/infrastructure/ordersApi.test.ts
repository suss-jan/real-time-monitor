import { expect, test, vi, afterEach } from "vitest";
import { parseOrders, fetchOrders } from "@/infrastructure/ordersApi";
import { orderKey } from "@/features/orders/orderModels";
const order = {
  serverId: 1,
  targetId: 1001,
  tradingDate: "2026-12-16",
  sourceTime: "09:30:00.500",
  state: "",
};
test("preserves empty states and distinct servers", () => {
  const rows = parseOrders([order, { ...order, serverId: 2 }]);
  expect(rows[0].state).toBe("");
  expect(rows.map(orderKey)).toEqual(["1:1001", "2:1001"]);
});
test("rejects duplicate or missing identities", () => {
  expect(() => parseOrders([order, order])).toThrow();
  expect(() => parseOrders([{ ...order, targetId: null }])).toThrow();
});

afterEach(() => { vi.unstubAllGlobals(); });

test("loads the order snapshot", async () => {
  const request = vi.fn().mockResolvedValue(Response.json([order]));
  vi.stubGlobal("fetch", request);
  await expect(fetchOrders()).resolves.toEqual([order]);
  expect(request).toHaveBeenCalledWith("/api/orders", expect.any(Object));
});

test("reports an unavailable API", async () => {
  vi.stubGlobal("fetch", async () => new Response(null, { status: 503 }));
  await expect(fetchOrders()).rejects.toThrow("503");
});
