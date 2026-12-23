import { expect, test } from "vitest";
import { splitChanges } from "@/features/orders/orderModels";
test("only update a matching server and target pair", () => {
  const row = {
    serverId: 1,
    targetId: 1001,
    state: "Filled",
    tradingDate: "2026-03-18",
    sourceTime: "09:30:00.000",
  };
  const other = { ...row, serverId: 2 };
  expect(splitChanges([row, other], (key) => key === "1:1001")).toEqual({
    add: [other],
    update: [row],
  });
});
