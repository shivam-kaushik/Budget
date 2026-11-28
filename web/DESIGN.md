# Budget web: design contract

Status: draft for user review. The user must review this file before Task 18 starts.

Code reads every value below from `src/design/tokens.ts`. Do not copy hex strings into components.
If this file and `tokens.ts` disagree, fix both in the same commit. `tokens.test.ts` checks the contrast rules.

## 1. Direction

- **Product.** A personal, private budgeting app. It runs on one machine and is only reached over loopback.
- **Hero.** A "spending city": one tower per category, height = spend for the selected month. A month scrubber sits under the city.
- **Secondary.** 2D panels beside or below the city hold insights, the category table, merchants and subscriptions.
- **Mood.** Calm, premium, trustworthy. A quiet architectural model on a desk, not a game and not a trading terminal.
- **Mode.** Operate. Precision and restraint beat spectacle. The city is the one expressive surface. The panels are plain, dense and easy to scan.
- **Anti-references.** Neon "fintech" gradients, glassmorphism, glowing grid floors, confetti, count-up number tickers, red/green traffic-light dashboards.
- **Material metaphor.** Matte painted architectural-model blocks on a warm paper base (light) or a deep ink base (dark). Light reads as late-afternoon daylight.

## 2. Colour

### 2.1 Theme surfaces and text

| Token | Light | Dark | Use |
|---|---|---|---|
| `bg` | `#f4f2ee` | `#0f1216` | page and 3D clear colour |
| `ground` | `#e9e6df` | `#161a20` | 3D ground plane |
| `surface` | `#fbfaf7` | `#161a20` | panels |
| `raised` | `#ffffff` | `#1d222a` | popovers, tooltips, the active panel |
| `border` | `#dedad2` | `#2a303a` | hairlines, table rules |
| `text` | `#1a1d23` (15.10:1) | `#e8eaed` (15.58:1) | body and headings |
| `textMuted` | `#5a606b` (5.66:1) | `#9aa1ab` (7.21:1) | labels, axis text, captions |
| `focus` | `#2f4fb8` (6.41:1) | `#8fb0ff` (8.78:1) | 2px focus ring, 2px offset |
| `over` | `#9b2c22` (6.76:1) | `#ff8a7a` (8.20:1) | "above baseline" delta text, always with an up-arrow glyph and a sign |
| `under` | `#1d6b3a` (5.84:1) | `#6fd394` (10.21:1) | "below baseline" delta text, always with a down-arrow glyph and a sign |

All ratios are WCAG contrast against that theme's `bg`.
Rule: text uses only text tokens. Text never uses a category colour. A coloured swatch next to the text carries the category identity.

### 2.2 Category colours (13)

The order is the API order (`categories.json`). The city sorts towers by spend, so list neighbours are not space neighbours.

| Category | Light | ratio vs `#f4f2ee` | Dark | ratio vs `#0f1216` |
|---|---|---|---|---|
| `Groceries` | `#1f6b33` | 5.85 | `#2a8c48` | 4.42 |
| `Dining` | `#c8439a` | 3.97 | `#e05aa6` | 5.53 |
| `Transit` | `#6b8a10` | 3.57 | `#95a830` | 7.08 |
| `Car/Gas` | `#1f55b0` | 6.29 | `#3a72de` | 4.15 |
| `Shopping` | `#c85a12` | 3.81 | `#e8782e` | 6.40 |
| `Entertainment` | `#5a3fc0` | 6.46 | `#7d62e6` | 4.26 |
| `Subscriptions` | `#a07a00` | 3.56 | `#bb8f0c` | 6.30 |
| `Bills` | `#a82830` | 6.24 | `#d0393f` | 3.88 |
| `Travel` | `#00809e` | 4.10 | `#1fb0c0` | 7.18 |
| `Health` | `#8a4818` | 6.22 | `#a8622e` | 3.98 |
| `Transfers` | `#7d838c` | 3.42 | `#737a85` | 4.34 |
| `Card payment` | `#4f5560` | 6.71 | `#9aa1ab` | 7.21 |
| `Uncategorized` | `#6e6a8a` | 4.59 | `#a39fc4` | 7.43 |

All 26 colours also clear 3:1 against their theme's `ground` (lowest: light `#7d838c` at 3.07, dark `#d0393f` at 3.61).

**How it was built (dataviz method).**

- The 10 spending categories take chromatic hues. The two spending-excluded categories (`Transfers`, `Card payment`, see `SPENDING_EXCLUDED`) and `Uncategorized` take neutrals. They are not "spending identities", so they are not given hues.
- Lightness alternates in two tiers per theme, so neighbours differ in lightness as well as hue. This is what keeps them apart under colour-blindness.
- The hue-to-category assignment was chosen by a search over permutations. Groceries = green and Bills = red were pinned. The search kept only orderings that pass every adjacent-pair gate in both themes.
- Validator: `dataviz/scripts/validate_palette.js`, adjacent pairs, Machado 2009 CVD simulation, run on the 10 chromatic slots:
  - light (surface `#f4f2ee`): lightness band PASS, chroma floor PASS. CVD worst adjacent ΔE 12.0 (deutan, Bills↔Subscriptions), target ≥8, PASS. Tritan 12.9. Normal-vision worst ΔE 19.4, floor 15, PASS. Contrast all ≥3:1, PASS.
  - dark (surface `#0f1216`): lightness band PASS, chroma floor PASS. CVD worst adjacent ΔE 10.6 (deutan, Bills↔Subscriptions) PASS. Tritan 15.4. Normal-vision worst ΔE 20.1 PASS. Contrast all ≥3:1, PASS.
- The three neutrals fail the chroma floor on purpose. They are told apart by lightness, by label and by material (§5.4).

**Limits. These are binding on later tasks.**

- The palette is validated for **adjacent** pairs only. Thirteen colours cannot pass all-pairs. Any view where non-neighbours touch (a scatter, a legend grid, a pie) must direct-label every mark or offer the table view. Never use a pie.
- Identity is never carried by colour alone. Every tower has a visible text label, and every 2D mark has a legend entry or a direct label.
- `Bills` red sits near the `over` red. Status always ships with a glyph, a sign and a label, so the two never get confused.

## 3. Typography

- **UI and display:** `Manrope Variable` (`@fontsource-variable/manrope`). Its humanist geometry reads calm and premium, and it has tabular figures.
- **Figures:** `JetBrains Mono Variable` (`@fontsource-variable/jetbrains-mono`). Use it only for money columns in tables and for scrubber tick labels, where digits must align.
- Every money value in sans text sets `font-variant-numeric: tabular-nums`. Money is always formatted by `fmtCents` (Task 16).
- Fonts are bundled from `@fontsource` and imported in `main.tsx`. Never load fonts from a remote URL.

| Token | px | Use |
|---|---|---|
| `xs` | 12 | captions, axis ticks |
| `sm` | 14 | table body, labels |
| `md` | 16 | body |
| `lg` | 20 | panel titles |
| `xl` | 28 | page title ("Budget") |
| `xxl` | 40 | the month total hero number |

- Line height: `tight` 1.15 for headings and numbers, `body` 1.5 for everything else.
- Weights: `regular` 400, `medium` 500 for labels, `strong` 650 for headings and the hero number.
- Do not use all-caps tracking.

## 4. Space, radii, elevation

- Spacing uses a 4px base: `1`=4, `2`=8, `3`=12, `4`=16, `5`=24, `6`=32, `7`=48, `8`=64.
  - Panel padding is `5` (24).
  - The gap between panels is `4` (16).
  - Table row height is 36px (`sm` text plus `2` padding).
- Radii: `sm` 4 (chips, swatches), `md` 8 (inputs, buttons), `lg` 12 (panels), `pill` 999 (the scrubber thumb).
- Elevation in light mode uses shadow:
  - `1`: `0 1px 2px rgba(26,29,35,.06), 0 1px 1px rgba(26,29,35,.04)` for panels
  - `2`: `0 4px 12px rgba(26,29,35,.08), 0 1px 3px rgba(26,29,35,.06)` for popovers
- Elevation in dark mode uses the `raised` surface plus a hairline ring instead of shadow:
  - `1`: `0 0 0 1px rgba(255,255,255,.04)`
  - `2`: `0 0 0 1px rgba(255,255,255,.07)`
- Category swatch: a 10×10px square, radius `sm`.

## 5. 3D scene ("spending city")

### 5.1 Camera

- Perspective camera. Field of view: **35°**. Elevation: **30°** above the ground plane. Azimuth: **−20°**, a slight three-quarter view so tower faces read.
- Distance fits every tower's bounding box (footprint plus height) with a 10% margin, at 16:9 and at 1:1 (`cameraFor` in `src/scene/layout.ts`).
- Orbit is limited (`scene.orbit`):
  - elevation 15°–60°
  - azimuth ±45°
  - no panning below the ground
  - zoom 0.6×–1.5× of the fit distance
- A "reset view" control returns to the default over `cameraResetMs`.

### 5.2 Layout

- A near-square grid (`ceil(sqrt(n))` columns, filled row by row), towers sorted by current spend, largest first. **spacing = 1.6** world units. The grid is shifted so the centroid of the occupied cells is at the origin.
- Tower footprint: **1.0 × 1.0** units. The gap between towers is 0.6.
- Height = `current_cents / max(current_cents across categories) * maxHeight`, with **maxHeight = 10**. A non-zero spend is at least `minHeight` **0.05** high. A zero or negative (net refund) spend has height 0.
- Every tower stands on a `foundationHeight` **0.04**-high "foundation slab", so a zero-spend slot stays visible and clickable. The tower body (height = spend) sits on top of it.
- Labels: the category name sits on the ground in front of each tower (`xs`, `textMuted`), via drei `Text` or an HTML overlay. The value appears on hover or focus.

### 5.3 Lighting

- One `hemisphereLight`: sky = `bg`, ground = `ground`. Intensity 0.9 in light mode, 0.55 in dark mode.
- One directional key light: elevation 50°, azimuth −35°, intensity 1.6, placed `keyLight.distance` **30** units from the origin.
  - It casts soft shadows onto the ground plane only (PCF soft, `shadowMapSize` 1024² map).
  - Shadow opacity (`shadowOpacity`) is 0.25 in light mode and 0.4 in dark mode.
- No point lights, no bloom, no post-processing, no environment HDRI (it would be a remote or extra asset).

### 5.4 Materials

- Towers use `meshStandardMaterial` in the category colour, roughness **0.55**, metalness **0.05**. Matte painted model, no gloss.
- The excluded categories (`Transfers`, `Card payment`) are "ghost" towers: transparent, opacity **0.35**, `depthWrite: false`. They are shown for context but read as not-spending.
- Ground: `meshStandardMaterial` in `ground`, `groundRoughness` **1**. No grid lines.
- Flat ground decals (rings, the shadow catcher) are lifted `decalY` **0.005** so they never z-fight the ground.
- Recurring-charge rings: one flat ring per subscription in the `Subscriptions` colour, `recurringRingWidth` **0.06** wide.
- Clear colour: `bg`.

### 5.5 Interaction states

- Hover or keyboard focus on a tower:
  - emissive = the tower's own category colour, `emissiveIntensity` **0.35**, eased in and out over `hoverMs`
  - the cursor becomes a pointer
  - a tooltip shows the name, amount and the delta vs baseline
- Selected tower: the same emissive, plus a `focus`-colour outline ring on the ground around its footprint (`selectedRing` inner **0.78**, outer **0.84** × footprint).
- Every tower is reachable by keyboard and screen reader. A roving-tabindex list mirrors the towers in the DOM, and the arrow keys move between them. This is a global constraint.
- No WebGL: show the 2D-only layout. The category table becomes the hero.

## 6. Motion

Motion exists only to show a change of state, to keep spatial continuity, or to guide attention. All values live in `tokens.motion`.

| What | Duration | Easing | Notes |
|---|---|---|---|
| Tower height on month change | `towerMs` **600ms** | `towerEasing` **cubic-bezier(0.22, 1, 0.36, 1)** | interpolate scale-y from the on-screen height to the new height (a change mid-animation retargets from where the towers are). **No stagger**: all towers move together, because month changes are keyboard-driven and frequent |
| Hover emissive in/out, button press feedback | `hoverMs` **120ms** | `hoverEasing` linear | emissive colour = category colour, intensity 0 → **0.35** |
| Scrubber thumb and track fill | `scrubberMs` **180ms** | `scrubberEasing` **cubic-bezier(0.4, 0, 0.2, 1)** | dragging tracks the pointer 1:1 with no easing; easing applies only on keyboard or click jumps |
| Panel content swap / enter | `panelMs` **240ms** | `panelEasing` **cubic-bezier(0.22, 1, 0.36, 1)** | opacity 0→1 plus translateY 8px→0; transform and opacity only |
| Camera reset | `cameraResetMs` **600ms** | `towerEasing` | only when the user asks; the camera never moves by itself |

**Never animates:**

- money and number text (no count-up tickers; values swap instantly)
- category colours
- table rows and sorting
- layout properties (width, height, top, left, margin, padding)
- the ground plane and the lights
- the camera, except an explicit reset
- page load (the city appears at its final heights on first render)

**Reduced motion** (`prefers-reduced-motion: reduce`):

- every duration becomes `reducedMs` = 0
- towers, camera and panels jump to the end state
- only the hover emissive may still change, and it changes instantly

Use `motion/react` (`motion` package) for 2D. Use `useFrame` damping inside r3f for 3D. Both read the same tokens.

## 7. 2D panels (Task 19)

Panels sit in a grid under the category table: `repeat(auto-fit, minmax(min(100%, 340px), 1fr))`, gap `4`. Each panel is a `<section>` named by its `<h2>` (`lg`, `strong`), on `surface`, radius `lg`, elevation `1`, padding `5`. Trends spans the full row.

- **Overview** (the hero): month label, `xxl` total, then the vs-average line. Direction is an arrow glyph plus a word plus the number, never colour alone: `▲ 12% vs average` / `▼ 8% vs average` (the glyph is `aria-hidden`; screen readers hear "up 12% vs average"), `0% vs average` with no glyph, and `No average yet` when the API sends `null`. `over` / `under` colour is secondary.
- **Insights**: the API's text verbatim, one list item each.
- **Merchants**: the merchants for the selected category (tower click or category-table button) in the current month; all categories when nothing is selected. "Show all categories" clears the selection.
- **Review**: one row per Uncategorized merchant, with a labelled `<select>` (every category except Uncategorized) and an "Apply" button. Results go to an always-mounted `role="status"` line: `Updated 1 transaction` / `Updated {n} transactions`, `Couldn't update {merchant}.`, or `Choose a category for {merchant} first.` After a successful apply, focus moves to that status line, because the applied row leaves the queue, and that row's Apply stays disabled until the refetch replaces it.
- **Subscriptions**: merchant, typical amount, cadence, last charge.
- **Trends**: stacked bars per month (d3-scale `scaleBand` + `scaleLinear`, geometry in the pure `stackBars`), one segment per category-month, in the category colours, with a 2px `surface` stroke as the gap between segments. A legend lists every series. Axis text is `xs` `textMuted` mono; month ticks read "Aug 26". The SVG is `role="img"` with `<title>` and `<desc>` (range and highest month) and is capped at its 720px viewBox width so text stays at token size. Each segment has a native `<title>` tooltip. A "Show data table" / "Hide data table" toggle (`aria-expanded`) reveals a table of the same numbers. A net refund month draws as zero height; the table shows the real signed value.

Tables in panels use `panel-table`: `sm` text, 36px rows, `border` hairlines, money in mono right-aligned; the caption is visually hidden because the panel heading already names it.

### 7.1 Empty states

| Panel | Copy |
|---|---|
| Overview | `Nothing spent in {month}.` |
| Insights | `Nothing stands out this month.` |
| Merchants | `No {category} merchants in {month}.` / `No merchants in {month}.` |
| Review | `Nothing to review. Every merchant has a category.` |
| Subscriptions | `No recurring charges found.` |
| Trends | `No monthly history yet.` |

A failed panel fetch shows a notice in that panel only: `Couldn't load merchants.`, `Couldn't load trends.`, `Couldn't load the review queue.`, `Couldn't load subscriptions.` A later successful fetch replaces it. Only a months or overview failure shows the page-wide `Couldn't load data.` While merchants for a new month or category load, the panel shows `Loading merchants…`, never the previous rows.

### 7.2 Panel motion

Panels never animate on first render. When their content swaps (Insights on month change, Merchants on month or category change), the new content enters over `panelMs` with `panelEasing`, opacity 0→1 and translateY 8px→0. The duration comes from App's `MotionConfig` and becomes `reducedMs` (0) under reduced motion. Money text, the Overview and table rows never animate.
