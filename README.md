# Budget

A local-only, privacy-first expense tracker. Import bank statements (Amex CA and
Rogers CSV, OFX, or PDF), categorize spending, and explore it in a 3D dashboard.

## Privacy guarantees

- Nothing leaves your machine: no network calls, no analytics, no remote assets.
  The only listener is the dashboard API on `127.0.0.1`.
- Statements are scrubbed on import. Names, card numbers, emails, phone numbers,
  postal codes and long digit runs are replaced with tokens before anything is stored.
- A last-line guard re-checks every scrubbed row and aborts the whole import on a hit.
- Error messages never include statement text or your configured names.
- Only a whitelist of columns is read from a statement; the rest is never touched.
- No AI or LLM anywhere: parsing, scrubbing and categorizing are plain Python code
  (regex and rules). The app never calls any outside service.

## Setup

```sh
uv sync
cp budget.example.toml budget.toml
```

Edit `budget.toml` (it is git-ignored in your own copy; never commit it):

- `owner_names`: put your real name(s). Import refuses to run while the
  `YOUR NAME` placeholder is still there.
- `deny_terms`: add forms the name check cannot derive, such as initials or
  truncated names (for example `JANED`).

## Use

```sh
uv run budget import FILE...   # CSV, OFX or PDF: scrub, dedupe, categorize, store
uv run budget recategorize     # re-apply built-in rules to uncategorized rows
uv run budget review           # assign categories to unknown merchants
uv run budget summary          # spending for the latest month (--month YYYY-MM)
```

Dashboard:

```sh
cd web && pnpm install && cd ..
make web-build
uv run budget dashboard
```

The dashboard also has an **Import** panel: choose a PDF, CSV or OFX file. The file goes
only to the local server on `127.0.0.1`, is held in memory, is scrubbed, and is never
saved. The panel reports counts and the kinds of data removed, never the text.

You can delete the original statement files after a successful import.

## PDF statements

PDF parsing keeps only lines shaped `date [date] description amount` and drops every
other line (name, address, card number, balances) before scrubbing. Layouts vary by
bank, so this is best-effort: compare the "added" count with your statement. Lines
with no year (`Jan 12`) take the year from the statement text; if that is ambiguous the
import fails instead of guessing. Scanned (image-only) PDFs are not supported: there
is no OCR. Password-protected PDFs must be unlocked first.

## Using this with an AI assistant

The app itself never sends data anywhere. But an AI coding assistant (such as the one
that built this) sees whatever you show it: files it opens, command output it runs, text
you paste. Run `budget import` and the dashboard in your own terminal, and do not open,
paste or `cat` real statements or the database in the assistant session.

## Before first real import

The Amex and Rogers CSV layouts are **assumed**, not verified against real exports.
Before importing, confirm these against your own file by looking at the header line
and one date cell only (do not paste data rows anywhere):

- column headers (`src/budget/parsers/profiles/*.toml`)
- date format (Amex: `01 May 2026` style; Rogers: ISO `2026-05-01`)
- sign convention (charges positive, refunds/payments negative)
- file encoding (UTF-8 with optional BOM)

If anything differs, edit the profile TOML. Import fails with a static error rather
than guessing.

## Development

```sh
make check    # ruff, format, mypy --strict, pytest (100% branch coverage)
make verify   # check + thorough + web-check + web-build + e2e + mutation tests
```
