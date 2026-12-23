import { expect, it } from "vitest";
import { columns } from "@/features/orders/OrderColumns";

it("keeps the live default aligned with the five source fields", () => {
  expect(columns(false, false).map((c) => c.field)).toEqual([
    "targetId",
    "state",
    "serverId",
    "tradingDate",
    "sourceTime",
  ]);
});

it("includes enrichment only when requested or previewing the layout", () => {
  for (const sample of [false, true]) {
    const fields = columns(true, sample).map((c) => c.field);
    expect(fields).toContain("filledPct");
    expect(new Set(fields).size).toBe(fields.length);
  }
  expect(columns(false, true).map((c) => c.field)).toContain("symbol");
});
