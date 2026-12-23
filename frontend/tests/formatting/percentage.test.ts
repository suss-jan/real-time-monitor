import { expect, it } from "vitest";
import { percentage } from "@/formatting/percentage";

it("leaves missing percentages blank and preserves zero", () => {
  expect(percentage()).toBe("");
  expect(percentage(NaN)).toBe("");
  expect(percentage(0)).toBe("0.0%");
  expect(percentage(42.18)).toBe("42.2%");
});
