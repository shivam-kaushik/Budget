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
  ground: string;
  surface: string;
  raised: string;
  border: string;
  text: string;
  textMuted: string;
  focus: string;
  over: string;
  under: string;
  category: Record<Category, string>;
}

export const themes: Record<ThemeName, Theme> = {
  light: {
    bg: "#f4f2ee",
    ground: "#e9e6df",
    surface: "#fbfaf7",
    raised: "#ffffff",
    border: "#dedad2",
    text: "#1a1d23",
    textMuted: "#5a606b",
    focus: "#2f4fb8",
    over: "#9b2c22",
    under: "#1d6b3a",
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
    bg: "#0f1216",
    ground: "#161a20",
    surface: "#161a20",
    raised: "#1d222a",
    border: "#2a303a",
    text: "#e8eaed",
    textMuted: "#9aa1ab",
    focus: "#8fb0ff",
    over: "#ff8a7a",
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
      "Card payment": "#9aa1ab",
      Uncategorized: "#a39fc4",
    },
  },
};

export const type = {
  sans: "'Manrope Variable', system-ui, sans-serif",
  mono: "'JetBrains Mono Variable', ui-monospace, monospace",
  sizePx: { xs: 12, sm: 14, md: 16, lg: 20, xl: 28, xxl: 40 },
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
export const radius = { sm: 4, md: 8, lg: 12, pill: 999 } as const;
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
  towerMs: 600,
  towerEasing: [0.22, 1, 0.36, 1],
  hoverMs: 120,
  hoverEasing: [0, 0, 1, 1], // linear
  hoverEmissiveIntensity: 0.35,
  scrubberMs: 180,
  scrubberEasing: [0.4, 0, 0.2, 1],
  panelMs: 240,
  panelEasing: [0.22, 1, 0.36, 1],
  cameraResetMs: 600,
  reducedMs: 0,
} as const;

export const scene = {
  cameraElevationDeg: 30,
  cameraAzimuthDeg: -20,
  fovDeg: 35,
  maxHeight: 10,
  spacing: 1.6,
  footprint: 1.0,
  minHeight: 0.05,
  foundationHeight: 0.04,
  excludedOpacity: 0.35,
  groundRoughness: 1,
  // Selected-tower outline ring on the ground, as fractions of the footprint.
  selectedRing: { inner: 0.78, outer: 0.84 },
  recurringRingWidth: 0.06,
  // Lift for flat ground decals (rings, shadow catcher) so they don't z-fight the ground.
  decalY: 0.005,
  roughness: 0.55,
  metalness: 0.05,
  keyLight: { elevationDeg: 50, azimuthDeg: -35, intensity: 1.6, distance: 30 },
  hemiIntensity: { light: 0.9, dark: 0.55 },
  shadowOpacity: { light: 0.25, dark: 0.4 },
  shadowMapSize: 1024,
  orbit: {
    elevationDeg: { min: 15, max: 60 },
    azimuthDeg: { min: -45, max: 45 },
    zoom: { min: 0.6, max: 1.5 },
  },
} as const;
