import { expect, test } from "vitest";
import { actionFor } from "@/infrastructure/liveOrders";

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
