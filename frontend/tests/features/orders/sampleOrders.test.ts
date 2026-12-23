import { expect, it } from "vitest";
import { sampleRows } from "@/features/orders/sampleOrders";
import { orderKey } from "@/features/orders/orderModels";

it("uses unique sample keys and includes both zero and full fills", () => {
  const rows = sampleRows();
  expect(new Set(rows.map(orderKey)).size).toBe(rows.length);
  expect(rows.map((row) => row.filledPct)).toEqual(
    expect.arrayContaining([0, 100]),
  );
});
