import categories from "../api/__fixtures__/categories.json";
import { CATEGORIES, themes } from "./tokens";

const lum = (hex: string): number => {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a: string, b: string): number => {
  const [x, y] = [lum(a), lum(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
};

test("categories match the API contract fixture", () => {
  expect([...CATEGORIES]).toEqual(categories);
});

test.each(["light", "dark"] as const)(
  "%s: every category colour has >=3:1 vs bg and ground",
  (name) => {
    const t = themes[name];
    expect(Object.keys(t.category)).toEqual(categories);
    for (const hex of Object.values(t.category)) {
      expect(ratio(hex, t.bg)).toBeGreaterThanOrEqual(3);
      expect(ratio(hex, t.ground)).toBeGreaterThanOrEqual(3);
    }
    expect(ratio(t.text, t.bg)).toBeGreaterThanOrEqual(7);
    expect(ratio(t.textMuted, t.bg)).toBeGreaterThanOrEqual(4.5);
  },
);

test.each(["light", "dark"] as const)("%s: accent controls and delta colours are readable", (name) => {
  const t = themes[name];
  expect(ratio(t.accentInk, t.accent)).toBeGreaterThanOrEqual(4.5);
  expect(ratio(t.over, t.surface)).toBeGreaterThanOrEqual(4.5);
  expect(ratio(t.under, t.surface)).toBeGreaterThanOrEqual(4.5);
  expect(ratio(t.textMuted, t.surface)).toBeGreaterThanOrEqual(4.5);
});
