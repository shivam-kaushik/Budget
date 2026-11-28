import fc from "fast-check";
import { fmtCents } from "./money";

describe("fmtCents", () => {
  it.each([
    [0, "$0.00"],
    [5, "$0.05"],
    [100, "$1.00"],
    [123456, "$1,234.56"],
    [-1200, "-$12.00"],
    [-5, "-$0.05"],
    [100000000, "$1,000,000.00"],
  ])("formats %i as %s", (cents, out) => {
    expect(fmtCents(cents)).toBe(out);
  });

  it("rejects non-integers", () => {
    expect(() => fmtCents(1.5)).toThrow(RangeError);
    expect(() => fmtCents(Number.NaN)).toThrow(RangeError);
  });

  it("matches the shape for any integer", () => {
    fc.assert(
      fc.property(fc.integer({ min: -1e9, max: 1e9 }), (n) => {
        expect(fmtCents(n)).toMatch(/^-?\$\d{1,3}(,\d{3})*\.\d{2}$/);
      }),
    );
  });

  it("parses back to the same integer", () => {
    fc.assert(
      fc.property(fc.integer({ min: -1e9, max: 1e9 }), (n) => {
        const s = fmtCents(n);
        const digits = Number(s.replace(/[-$,.]/g, ""));
        expect(s.startsWith("-") ? -digits : digits).toBe(n);
      }),
    );
  });
});
