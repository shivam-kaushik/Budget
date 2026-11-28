import { CATEGORIES, themes } from "../design/tokens";
import { palette } from "./palette";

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

test("all 13 categories have light and dark colours matching the tokens", () => {
  expect(Object.keys(palette)).toEqual([...CATEGORIES]);
  for (const c of CATEGORIES) {
    expect(palette[c].light).toBe(themes.light.category[c]);
    expect(palette[c].dark).toBe(themes.dark.category[c]);
  }
});

test.each(["light", "dark"] as const)(
  "%s: colours are distinct and >=3:1 vs bg and ground",
  (name) => {
    const colours = CATEGORIES.map((c) => palette[c][name]);
    expect(new Set(colours).size).toBe(13);
    for (const hex of colours) {
      expect(ratio(hex, themes[name].bg)).toBeGreaterThanOrEqual(3);
      expect(ratio(hex, themes[name].ground)).toBeGreaterThanOrEqual(3);
    }
  },
);
