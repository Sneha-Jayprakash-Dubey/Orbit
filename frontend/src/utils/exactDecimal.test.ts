import { describe, expect, it } from "vitest";
import {
  calculateLineTotalPaise,
  formatRupees,
  formatScaledInteger,
  parseScaledInteger,
} from "./exactDecimal";

describe("exact decimal conversions", () => {
  it("parses money directly to paise without binary floating-point conversion", () => {
    expect(parseScaledInteger("1250", 2)).toBe(125000);
    expect(parseScaledInteger("1250.50", 2)).toBe(125050);
    expect(parseScaledInteger("0.01", 2)).toBe(1);
    expect(parseScaledInteger("90071992547409.91", 2)).toBe(Number.MAX_SAFE_INTEGER);
    expect(parseScaledInteger("90071992547409.92", 2)).toBeNull();
  });

  it("parses supported quantities to milli-units and rejects excess precision", () => {
    expect(parseScaledInteger("2.125", 3)).toBe(2125);
    expect(parseScaledInteger("0.001", 3)).toBe(1);
    expect(parseScaledInteger("2.0001", 3)).toBeNull();
  });

  it("rejects malformed, non-positive, and over-precision values", () => {
    for (const value of ["", "  ", "-1", "+1", "1e3", "1,000", "1.001", "0", "0.00"]) {
      expect(parseScaledInteger(value, 2), value).toBeNull();
    }
  });

  it("formats scaled integers without changing their decimal value", () => {
    expect(formatScaledInteger(125050, 2)).toBe("1250.50");
    expect(formatScaledInteger(2125, 3)).toBe("2.125");
    expect(formatRupees(2450)).toBe("₹24.50");
    expect(formatRupees(123456789)).toBe("₹12,34,567.89");
    expect(formatRupees(Number.MAX_SAFE_INTEGER)).toBe("₹9,00,71,99,25,47,409.91");
  });

  it("uses integer half-up rounding for line totals", () => {
    expect(calculateLineTotalPaise(500, 1)).toBe(1);
    expect(calculateLineTotalPaise(1500, 101)).toBe(152);
    expect(calculateLineTotalPaise(Number.MAX_SAFE_INTEGER, Number.MAX_SAFE_INTEGER)).toBeNull();
  });
});
