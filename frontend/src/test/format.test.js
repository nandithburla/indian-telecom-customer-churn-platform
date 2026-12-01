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

describe("plain-language glossary helpers", async () => {
  const { featureLabel, featureValue, shortVersion } = await import("../utils/glossary.js");

  it("gives features friendly names and units", () => {
    expect(featureLabel("arpu")).toBe("Monthly spend");
    expect(featureValue("arpu", 1643.2)).toBe("₹1,643.2");
    expect(featureValue("days_since_last_recharge", 80)).toBe("80 days");
    expect(featureValue("has_secondary_sim", 1)).toBe("Yes");
    expect(featureValue("signal_strength_dbm", null)).toBe("not recorded");
  });

  it("shortens Git commit versions only", () => {
    expect(shortVersion("a89d8bcff4351c726904300d2087976ccdb53a1b")).toBe("a89d8bc");
    expect(shortVersion("2.0.0-local")).toBe("2.0.0-local");
  });
});
