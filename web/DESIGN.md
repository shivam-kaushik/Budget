# Budget web: design

Operate surface: a person reviewing their own money at a desk. Calm, dense, trustworthy.
Tokens live in `src/design/tokens.ts`; CSS reads them as custom properties set on `.shell`.

## Direction
- **Layout:** fixed sidebar (brand, in-page section links, privacy note) and a 12-column bento grid.
  Hero total and Import sit on the first row, so the way to add more statements is always visible.
  Below 1280px cells go full width; below 900px the sidebar becomes a top bar.
- **Theme:** follows the system. Dark is near-black ink with one mint accent; light is cool grey with a
  deeper green accent. The accent marks primary actions, the month scrubber and the review badge only.
- **Type:** Manrope Variable throughout; tabular numerals for every amount. Scale 12/13/15/18/26/44.
- **Charts:** category colours are fixed per category (validated at 3:1 against both surfaces).
  Spending is ranked bars with a tick for the 3-month average; Trends is stacked monthly bars.
  Change is always an arrow plus a signed number, never colour alone.
- **Motion:** bars grow in 500ms; panels re-enter in 240ms; hovers 140ms. All 0ms under reduced motion.
- **Import:** one drop zone, any number of PDF/CSV/OFX files, one result row per file, and it stays
  open so more can be added.

## Rules
- No 3D, no gradients on text, no decorative glass. Cards never nest.
- Every chart has a text equivalent (table, or an `aria-label` that lists the values).
- Contrast is enforced in `tokens.test.ts`.
