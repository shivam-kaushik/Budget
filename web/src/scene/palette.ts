import { CATEGORIES, themes, type Category } from "../design/tokens";

export const palette = Object.fromEntries(
  CATEGORIES.map((c) => [
    c,
    { light: themes.light.category[c], dark: themes.dark.category[c] },
  ]),
) as Record<Category, { light: string; dark: string }>;
