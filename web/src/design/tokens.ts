// Design tokens: the machine-readable half of web/DESIGN.md. Import these; never copy hex strings.

export const CATEGORIES = [
  "Groceries",
  "Dining",
  "Transit",
  "Car/Gas",
  "Shopping",
  "Entertainment",
  "Subscriptions",
  "Bills",
  "Travel",
  "Health",
  "Transfers",
  "Card payment",
  "Uncategorized",
] as const;

export type Category = (typeof CATEGORIES)[number];
export type ThemeName = "light" | "dark";

export interface Theme {
  bg: string;
  /** Chart and table background: the surface a chart sits on. */
  ground: string;
  sidebar: string;
  surface: string;
  raised: string;
  border: string;
  text: string;
  textMuted: string;
  accent: string;
  /** Text on an accent-filled control. */
  accentInk: string;
  focus: string;
  over: string;
  under: string;
  category: Record<Category, string>;
}

export const themes: Record<ThemeName, Theme> = {
  light: {
    bg: "#f3f4f7",
    ground: "#ffffff",
    sidebar: "#ffffff",
    surface: "#ffffff",
    raised: "#f6f7f9",
    border: "#e3e6ec",
    text: "#12141a",
    textMuted: "#586070",
    accent: "#0b7f5d",
    accentInk: "#ffffff",
    focus: "#2f4fb8",
    over: "#b3261e",
    under: "#146c3c",
    category: {
      Groceries: "#1f6b33",
      Dining: "#c8439a",
      Transit: "#6b8a10",
      "Car/Gas": "#1f55b0",
      Shopping: "#c85a12",
      Entertainment: "#5a3fc0",
      Subscriptions: "#a07a00",
      Bills: "#a82830",
      Travel: "#00809e",
      Health: "#8a4818",
      Transfers: "#7d838c",
      "Card payment": "#4f5560",
      Uncategorized: "#6e6a8a",
    },
  },
  dark: {
    bg: "#0a0c10",
    ground: "#12151b",
    sidebar: "#0d1015",
    surface: "#12151b",
    raised: "#1a1e27",
    border: "#252a36",
    text: "#eceef2",
    textMuted: "#9aa2b0",
    accent: "#5ee6b8",
    accentInk: "#04231a",
    focus: "#9db8ff",
    over: "#ff8f80",
    under: "#6fd394",
    category: {
      Groceries: "#2a8c48",
      Dining: "#e05aa6",
      Transit: "#95a830",
      "Car/Gas": "#3a72de",
      Shopping: "#e8782e",
      Entertainment: "#7d62e6",
      Subscriptions: "#bb8f0c",
      Bills: "#d0393f",
      Travel: "#1fb0c0",
      Health: "#a8622e",
      Transfers: "#737a85",
      "Card payment": "#9aa2b0",
      Uncategorized: "#a39fc4",
    },
  },
};

export const type = {
  sans: "'Manrope Variable', system-ui, sans-serif",
  sizePx: { xs: 12, sm: 13, md: 15, lg: 18, xl: 26, xxl: 44 },
  lineHeight: { tight: 1.15, body: 1.5 },
  weight: { regular: 400, medium: 500, strong: 650 },
} as const;

export const space = {
  1: 4,
  2: 8,
  3: 12,
  4: 16,
  5: 24,
  6: 32,
  7: 48,
  8: 64,
} as const;
export const radius = { sm: 6, md: 10, lg: 16, pill: 999 } as const;
export const elevation = {
  light: {
    1: "0 1px 2px rgba(26, 29, 35, 0.06), 0 1px 1px rgba(26, 29, 35, 0.04)",
    2: "0 4px 12px rgba(26, 29, 35, 0.08), 0 1px 3px rgba(26, 29, 35, 0.06)",
  },
  // Dark mode lifts with the `raised` surface plus a hairline border, not shadow.
  dark: {
    1: "0 0 0 1px rgba(255, 255, 255, 0.04)",
    2: "0 0 0 1px rgba(255, 255, 255, 0.07)",
  },
} as const;

export const motion = {
  hoverMs: 140,
  hoverEasing: [0.22, 1, 0.36, 1],
  barMs: 500,
  scrubberMs: 180,
  scrubberEasing: [0.4, 0, 0.2, 1],
  panelMs: 240,
  panelEasing: [0.22, 1, 0.36, 1],
  reducedMs: 0,
} as const;
