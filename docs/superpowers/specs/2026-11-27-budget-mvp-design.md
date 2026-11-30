# Budget MVP — Design Spec

**Date:** 2026-11-27
**Status:** Draft for review
**Audience:** single user (the author) first; multi-user web + mobile later.

## 1. Goal

A local-only personal expense tracker. Import credit card statements (Amex Canada, Rogers Bank first; any bank later), strip every piece of personal information, categorize each transaction without any AI service, and show spending insights and savings suggestions in a local dashboard.

## 2. Non-goals (MVP)

- No AI / LLM API calls. No network calls of any kind from the app.
- No bank login, scraping, Plaid, or open-banking integration.
- No multi-user, auth, cloud hosting, or mobile app (Phase 3+; see §10).
- No OCR (image-only PDFs). Text PDFs are supported (see §4).
- No budgets/alerts (Phase 2).
- Dashboard upload: a single `POST /api/import` raw-body endpoint, in-memory only (P4).

## 3. Privacy requirements (highest priority)

- **P1 Whitelist extraction.** Parsers read only these fields from a statement: transaction date, description, amount, status (to skip pending), and bank category. Every other column/field (card number, cardmember name, address, reference number, account id, balance, limit, rewards, merchant address/postal code) is never read into memory structures that leave the parser.
- **P2 Description scrubbing.** The description is the only free text kept. Before storage it is scrubbed:
  - card numbers and masked card fragments → `[CARD]`
  - emails → `[EMAIL]`
  - phone numbers → `[PHONE]`
  - Canadian postal codes → `[POSTAL]`
  - any digit run of 6+ digits → `[NUM]`
  - peer-to-peer transfer lines (keywords `INTERAC`, `E-TRANSFER`, `ETRANSFER`, `E-TRF`, `SEND MONEY`) → exactly `E-TRANSFER [PERSON]`
  - owner names and configured deny terms → `[PERSON]`
  - output is uppercased with whitespace collapsed.
- **P3 Leak guard.** After scrubbing, every description is checked again for:
  - Luhn-valid 13–19 digit sequences
  - 6+ digit runs
  - emails, phones, postal codes
  - owner names and deny terms

  Any hit aborts the whole import. Nothing is written. The error names the row number and the PII kind, never the value.
- **P4 No originals.** The app never copies, caches, or stores the uploaded statement file. It reads the file bytes into memory, and the user's own file is left where it is.
- **P5 No leaks via errors/logs.** No exception message, log line, or report produced by the app contains raw statement text.
- **P6 No network.** The app makes zero outbound connections. The only listener is the local API, bound to `127.0.0.1`. It rejects other `Host` headers (DNS-rebinding protection), rejects cross-origin writes, and sends `Content-Security-Policy: default-src 'self'`. The web bundle loads nothing remote: no CDN fonts, scripts or analytics.
- **P7 DB hygiene.** SQLite runs with `journal_mode=DELETE` and `secure_delete=ON`. The DB and config live in git-ignored paths.
- **P8 Scrub report.** Each import reports, per changed row, the cleaned description and the kinds of PII removed. It never includes the original text.

## 4. Supported inputs (MVP)

- Amex Canada CSV export.
- Rogers Bank CSV export.
- OFX/QFX files from any issuer, with Rogers and Amex recognized from the `<ORG>` tag.
- Text PDF statements (source `pdf`): only `date [date] description amount` lines are kept; best-effort per bank layout.

Each CSV bank is a TOML profile, so adding a bank means adding a data file, not code.

## 5. Money and sign conventions

- Amounts are stored as integer cents. Positive means money spent, negative means refund or credit.
- Amount text accepted:
  - `$`, thousands separators `,`, surrounding spaces
  - leading `-`
  - parentheses for negative values
  - trailing `CR` for credits (negative)
- Each profile declares `charge_sign` (`1` or `-1`) to map its convention onto ours.
- Pending transactions (as declared by the profile's status column) are skipped and counted.

## 6. Categories

`Groceries`, `Dining`, `Transit`, `Car/Gas`, `Shopping`, `Entertainment`, `Subscriptions`, `Bills`, `Travel`, `Health`, `Transfers`, `Card payment`, `Uncategorized`.

`Transfers` and `Card payment` are excluded from all spending totals.

Categorization order, first match wins:
1. User rules: an exact merchant key mapped to a category, stored in a JSON file.
2. Built-in regex rules applied to the scrubbed description.
3. The bank's own category string, mapped by keyword.
4. `Uncategorized`.

User corrections become user rules and recategorize all existing rows for that merchant.

## 7. Deduplication

- Transaction id = SHA-256 over: source, date, amount_cents, scrubbed description, and occurrence index. The occurrence index is the n-th identical (source, date, amount, description) row within the same file.
- Re-importing a file adds 0 rows.
- Two identical coffees on the same day in one file are both kept.
- The import report flags `overlap` when the file's date range already has rows from the same source. This warns about CSV + OFX double-imports, whose descriptions may differ.

## 8. Insights (rule-based, no AI)

- Monthly spending by category.
- Current month vs the mean of the previous 3 months that have data, per category.
- Top merchants by total.
- Recurring charges:
  - same merchant, 3 or more occurrences
  - amounts within ±10% of the median
  - median gap of 6–8 days (`weekly`), 25–35 days (`monthly`), or 360–370 days (`yearly`)
- Spikes: a category at least 30% above baseline **and** at least $50.00 above baseline.

Insight copy (exact):
- Spike: `{category} is {current} this month, {pct}% above your 3-month average ({baseline}).`
- Driver: `Biggest driver: {merchant} ({count} charges, {total}).`
- Recurring: `You have {n} recurring charges totalling {total}/month.`

Money is formatted as `$1,234.56` / `-$12.00`. Percentages are whole numbers.

## 9. Interfaces

- **CLI** `budget`:
  - `import FILE...`
  - `review` (interactive categorization of uncategorized merchants)
  - `summary [--month YYYY-MM]`
  - `dashboard`
- **Local JSON API** (FastAPI on `127.0.0.1:8765`): read-only views plus `POST /api/review` to recategorize a merchant. Money is integer cents in all responses. The API is also the future backend for the mobile app.
- **Custom web app** (React + TypeScript + Three.js via react-three-fiber), served by the API from `web/dist`:
  - **3D "spending city":**
    - one tower per category, height = the selected month's spend
    - a month scrubber animates the towers between months
    - hover shows the amount; click drills into that category's merchants
    - recurring charges are shown as rings
  - **2D panels:** Overview metrics, Insights, Trends, Merchants, Subscriptions, Review queue.
  - **Accessibility:**
    - an accessible 2D table carries the same data as the 3D scene
    - full keyboard navigation
    - `prefers-reduced-motion` turns off camera and tower animation
    - if WebGL is unavailable, the app falls back to 2D only
  - **Design:** direction set with the project's design skills (impeccable, dataviz, motion/animation skills) and recorded in `web/DESIGN.md`.
- **Config** `budget.toml` (git-ignored) with:
  - `owner_names` (required, non-empty)
  - `deny_terms`
  - `db_path` (default `data/budget.db`)
  - `rules_path` (default `data/rules.json`)

## 10. Later phases (out of scope here)

- Phase 2: PDF parsing, big-5 bank profiles, generic CSV column guessing, budgets.
- Phase 3: multi-user (auth, Postgres with row-level security, encryption at rest, PIPEDA consent/export/delete).
- Phase 4: Expo mobile app on a shared API.
- Optional: a local ML or local-LLM categorizer behind the same `categorize` interface.

## 11. Quality bar

- TDD: every task's tests are written and seen failing before its code.
- 100% line **and** branch coverage of `src/`. The only allowed exclusion is `if __name__ == "__main__":`.
- Property-based tests (Hypothesis) on every parser, the scrubber, the guard, dedupe and analytics. The `thorough` profile runs 5,000 examples per property.
- Network disabled during tests (`pytest-socket`).
- Mutation testing (`mutmut`):
  - 100% of mutants killed in `src/budget/privacy/`
  - ≥ 90% killed overall
- `ruff` and `mypy --strict` clean.
- Frontend:
  - 100% line, branch, function and statement coverage of `web/src` (Vitest v8)
  - `tsc --strict` and ESLint (including `jsx-a11y`) clean
  - property tests with fast-check
  - Playwright end-to-end and screenshot tests against the real local API
  - an API contract test shares JSON fixtures between Python and TypeScript
