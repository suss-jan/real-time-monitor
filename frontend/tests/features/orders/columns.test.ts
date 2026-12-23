import { expect, it } from "vitest";
import { columns } from "@/features/orders/OrderColumns";

it("keeps the live default aligned with the five source fields", () => {
  expect(columns(false).map((c) => c.field)).toEqual([
    "targetId",
    "state",
    "serverId",
    "tradingDate",
    "sourceTime",
  ]);
});

it("adds optional fields and retains live metadata in advanced mode", () => {
  const fields = columns(true).map((c) => c.field);
  expect(fields).toContain("filledPct");
  expect(fields).toContain("symbol");
  expect(fields).toContain("sourceTime");
  expect(new Set(fields).size).toBe(fields.length);
});
