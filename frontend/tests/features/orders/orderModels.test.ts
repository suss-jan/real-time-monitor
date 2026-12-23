import { describe, expect, it } from "vitest";
import {
  orderKey,
  splitChanges,
  type OrderRow,
} from "@/features/orders/orderModels";

const order: OrderRow = {
  serverId: 1,
  targetId: 1001,
  tradingDate: "2026-01-05",
  sourceTime: "09:30:00.000",
  state: "Working",
};

describe("orderKey", () => {
  it("combines server ID and target ID", () => {
    expect(orderKey(order)).toBe("1:1001");
  });

  it("distinguishes identical target IDs across servers", () => {
    expect(orderKey(order)).not.toBe(orderKey({ ...order, serverId: 2 }));
  });
});

describe("splitChanges", () => {
  it("adds a new order", () => {
    expect(splitChanges([order], () => false)).toEqual({
      add: [order],
      update: [],
    });
  });

  it("updates an existing order", () => {
    expect(splitChanges([order], () => true)).toEqual({
      add: [],
      update: [order],
    });
  });

  it("preserves the symbol and a zero fill percentage", () => {
    const enriched: OrderRow = { ...order, symbol: "NVDA", filledPct: 0 };
    const result = splitChanges([enriched], () => true);
    expect(result.update[0].symbol).toBe("NVDA");
    expect(result.update[0].filledPct).toBe(0);
  });

  it("updates only a matching server and target pair", () => {
    const other = { ...order, serverId: 2 };
    expect(splitChanges([order, other], (key) => key === "1:1001")).toEqual({
      add: [other],
      update: [order],
    });
  });
});
