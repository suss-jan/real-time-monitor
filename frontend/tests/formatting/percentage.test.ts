import { describe, expect, it } from "vitest";

import { percentage } from "@/formatting/percentage";

describe("percentage", () => {
  it("returns blank for missing values", () => {
    expect(percentage()).toBe("");
  });

  it("returns blank for invalid numbers", () => {
    expect(percentage(NaN)).toBe("");
    expect(percentage(Infinity)).toBe("");
  });

  it("preserves zero", () => {
    expect(percentage(0)).toBe("0.0%");
  });

  it("rounds to one decimal place", () => {
    expect(percentage(42.18)).toBe("42.2%");
  });

  it("displays a fully filled order", () => {
    expect(percentage(100)).toBe("100.0%");
  });
});
