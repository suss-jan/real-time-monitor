import { expect, test } from "vitest";
import { actionFor } from "../src/liveOrders";

const current = { instanceId: "a", version: 5 };
test("ignore buffered messages included in the snapshot", () => {
  expect(actionFor(current, current, false)).toBe("ignore");
  expect(actionFor(current, { ...current, version: 4 }, true)).toBe("ignore");
});
test("apply only consecutive deltas from the same store", () => {
  const next = { ...current, version: 6 };
  expect(actionFor(current, next, false)).toBe("apply");
  expect(actionFor(current, next, true)).toBe("reload");
  expect(actionFor(current, { ...current, version: 7 }, false)).toBe("reload");
  expect(actionFor(current, { instanceId: "b", version: 0 }, false)).toBe(
    "reload",
  );
});

import { splitChanges } from "../src/orderModels";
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
