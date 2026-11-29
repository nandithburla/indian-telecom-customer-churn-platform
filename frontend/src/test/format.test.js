// Unit tests for the formatting helpers.
import { describe, expect, it } from "vitest";
import { label, pct, rupees, toCsv } from "../utils/format.js";

describe("format helpers", () => {
  it("formats percentages", () => {
    expect(pct(0.1834)).toBe("18.3%");
    expect(pct(null)).toBe("–");
  });

  it("formats rupees with lakh and crore", () => {
    expect(rupees(15077998)).toBe("₹1.51 Cr");
    expect(rupees(308000)).toBe("₹3.08 L");
    expect(rupees(2330)).toBe("₹2,330");
  });

  it("turns feature names into labels", () => {
    expect(label("days_since_last_recharge")).toBe("Days since last recharge");
    expect(label("usage_change_pct")).toBe("Usage change %");
  });

  it("escapes CSV values", () => {
    const csv = toCsv([{ id: "A", reason: "drops; speed, signal" }, { id: "B", reason: 'say "hi"' }]);
    expect(csv.split("\n")[0]).toBe("id,reason");
    expect(csv).toContain('"drops; speed, signal"');
    expect(csv).toContain('"say ""hi"""');
  });
});
