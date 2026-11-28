# Budget MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local-only app that imports Amex Canada / Rogers Bank / OFX statements, strips all personal data, categorizes transactions with rules (no AI), stores them in SQLite, and shows insights in a CLI and a custom interactive 3D web app.

**Architecture:**
- **Python core:** a pipeline of small pure modules: parse → scrub → guard → categorize → store, then analytics and insights on top. Each parser returns only whitelisted fields. A leak guard re-checks every row and aborts the import before anything is written.
- **Local API:** a FastAPI service bound to `127.0.0.1` exposes the view-models as JSON. The future mobile app will reuse it.
- **Web app:** a React + Three.js app in `web/`, served by that API from `web/dist`. All 3D layout math lives in pure, tested TypeScript functions; components only render.

**Tech Stack:**
- Python 3.13 (pinned via uv), uv
- Python libraries: pandas, ofxtools, fastapi, uvicorn
- Python dev tools: pytest, pytest-cov, hypothesis, pytest-socket, httpx (for `TestClient` only), mutmut, ruff, mypy, pandas-stubs
- Web, on Node 22 LTS with pnpm:
  - Vite, React 19, TypeScript (strict)
  - three, @react-three/fiber, @react-three/drei, motion
  - d3-scale + d3-shape (2D charts), @fontsource (bundled fonts)
- Web dev tools: Vitest + @vitest/coverage-v8, @testing-library/react, jsdom, @react-three/test-renderer, fast-check, msw, Playwright, ESLint (typescript-eslint, jsx-a11y)
- Design skills (invoked by the implementer in Tasks 15–19):
  - `impeccable:impeccable`: design direction and `web/DESIGN.md`
  - `dataviz`: chart colours and marks
  - `emil-design-eng` / `ecc:motion-foundations` / `choreograph`: animation
  - `ecc:frontend-a11y`: accessibility

**Spec:** `docs/superpowers/specs/2026-11-27-budget-mvp-design.md`

## Global Constraints

**Environment and tooling**
- Python `>=3.13,<3.14`. Pin it with `uv python pin 3.13` (wheel availability for pandas).
- Source layout: `src/budget/`. Tests: `tests/`, mirroring the package path.
- Coverage: `--cov=budget --cov-branch --cov-fail-under=100`. No `# pragma: no cover` except `if __name__ == "__main__":`.
- Tests run with `--disable-socket`. Every test must pass offline.
- Hypothesis profiles:
  - `dev`: `max_examples=200`
  - `thorough`: `max_examples=5000`, `deadline=None`
  - selected by the `HYPOTHESIS_PROFILE` env var; default `dev`
- `ruff check` + `ruff format --check` + `mypy --strict src` must pass before every commit (`make check`).

**Data and privacy**
- Money is `int` cents everywhere. Never use `float` for money. Positive = spent, negative = credit.
- No exception message, log, print or report may contain raw statement text (spec P5).
- No module under `src/` imports `socket`, `urllib`, `http`, `requests` or `httpx`. Task 20 adds a test that enforces this.
- `.gitignore` must include `/data/`, `/statements/`, `budget.toml`, `*.ofx`, `*.qfx`, `/*.csv`.
- The API binds only to `127.0.0.1` (the constant `budget.api.HOST`); config can't override it. The API also:
  - checks `Host` headers with `TrustedHostMiddleware(allowed_hosts=["127.0.0.1","localhost"])`
  - accepts a `POST` only with `Content-Type: application/json` and an `Origin` header that's absent or equal to `http://127.0.0.1:8765` / `http://localhost:8765` (plus `http://localhost:5173` when `BUDGET_DEV=1`)
  - sends `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'`, `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer` on every response
- Web bundle: no remote URLs. Fonts come from `@fontsource`. No analytics or error-reporting SDKs.

**Web**
- `web/` uses pnpm. Run `pnpm check` (`tsc --noEmit && eslint . && vitest run --coverage`) before every commit that touches `web/`.
- Vitest coverage thresholds are `{lines:100, branches:100, functions:100, statements:100}`. Only `src/main.tsx` is excluded (bootstrap).
- Money in the web app is `number` integer cents from the API, formatted only by `fmtCents` (Task 16). It must match Python's `fmt_cents` output exactly.
- Accessibility:
  - every 3D interaction has a keyboard and screen-reader equivalent
  - `prefers-reduced-motion: reduce` disables tower, camera and panel animation
  - no WebGL → 2D-only layout
- Visuals follow `web/DESIGN.md` (Task 15). Implementers load the design skills named in each task before writing UI code.

**Test process**
- TDD: in every task, the test file is written and run red before any `src/` or `web/src/` code for it exists.

## Review Focus

1. **Real export columns differ from the assumed headers.** Expected behaviour: the import fails with `UnknownFormatError` naming the expected profiles, and does not mis-map columns. → Task 7 `test_header_mismatch_raises_unknown_format`.
2. **The same month imported as both CSV and OFX.** Expected: the report sets `overlap=True` and the CLI prints a warning. → Task 10 `test_overlap_flag_when_same_source_range_exists`, Task 13 `test_import_prints_overlap_warning`.
3. **A person's name inside a merchant string that isn't a transfer** (e.g. the owner's name in "PAYPAL *SHIVAM K"). Expected: scrubbed to `[PERSON]` via `owner_names`, and the guard catches it if scrubbing missed. → Task 4 `test_owner_name_inside_merchant`, Task 3 `test_guard_flags_owner_name_case_insensitive`.
4. **The browser has no WebGL, or reduced motion is set.** Expected: the 2D panels and the accessible table show the same numbers, nothing crashes, and there's no animation under reduced motion. → Task 18 `renders 2D fallback when WebGL unavailable`, `skips tower animation under reduced motion`; Task 19 Playwright `reduced-motion snapshot`.
5. **A malformed row in the middle of a file** (bad date or amount). Expected: the whole import aborts with the row number and column, the value is never shown, and nothing is written. → Task 5 `test_bad_amount_error_has_row_not_value`, Task 10 `test_parse_error_writes_nothing`.

---

## File Structure

```
pyproject.toml                    deps, scripts, pytest/coverage/ruff/mypy/mutmut config
Makefile                          check, test, thorough, mutate, web-check, e2e
.gitignore / budget.example.toml
src/budget/
  __init__.py
  models.py                       RawRow, CleanTxn, Category, SPENDING_EXCLUDED
  money.py                        parse_amount, fmt_cents
  config.py                       Config, load_config, ConfigError
  ids.py                          make_txn_id, assign_ids
  privacy/
    guard.py                      luhn_valid, find_pii, PiiHit, PiiLeakError
    scrub.py                      scrub, ScrubResult
  parsers/
    errors.py                     ParseError, UnknownFormatError
    profiles.py                   Profile, load_profiles
    profiles/amex_ca.toml
    profiles/rogers.toml
    csv_parser.py                 parse_csv
    ofx_parser.py                 parse_ofx
    detect.py                     parse_any
  categorize/
    merchant.py                   merchant_key
    defaults.py                   DEFAULT_RULES, BANK_CATEGORY_MAP
    rules.py                      load_user_rules, save_user_rule, categorize
  store/db.py                     connect, insert_txns, fetch_txns, set_category,
                                  uncategorized_merchants, has_rows_in_range
  pipeline.py                     import_bytes, ImportReport, RowChange
  analytics.py                    to_frame, spending, monthly_by_category,
                                  compare_to_baseline, top_merchants, recurring, spikes
  insights.py                     Insight, build_insights
  cli.py                          main
  api/__init__.py                 HOST, PORT, create_app, serve
  api/views.py                    pure view-model functions (DataFrame -> dict)
  api/routes.py                   JSON endpoints
  api/security.py                 host check, origin check, security headers
web/
  package.json / vite.config.ts / vitest.config.ts / playwright.config.ts / eslint.config.js
  DESIGN.md                       design direction (impeccable skill output)
  src/main.tsx                    bootstrap (coverage-excluded)
  src/App.tsx                     layout, month state, WebGL/reduced-motion switch
  src/api/types.ts                response types (mirror of API JSON)
  src/api/client.ts               fetch wrappers
  src/api/__fixtures__/*.json     contract fixtures written by Python tests
  src/lib/money.ts                fmtCents
  src/lib/env.ts                  hasWebGL, prefersReducedMotion
  src/scene/layout.ts             pure 3D layout math
  src/scene/palette.ts            category colours (dataviz skill)
  src/scene/SpendingCity.tsx      R3F scene: towers, rings, camera
  src/scene/Tower.tsx
  src/scene/RecurringRing.tsx
  src/components/MonthScrubber.tsx
  src/components/Overview.tsx / Insights.tsx / Trends.tsx / Merchants.tsx
  src/components/Subscriptions.tsx / ReviewQueue.tsx / DataTable.tsx
  e2e/*.spec.ts                   Playwright against the real API + seeded DB
tests/
  conftest.py                     hypothesis profiles, tmp db/config fixtures
  factories.py                    synthetic statements, Luhn card gen, canaries
  test_factories.py
  ... one test module per src module, same path ...
  test_e2e_privacy.py             canary end-to-end leak test
  contract/test_api_contract.py   writes web/src/api/__fixtures__/*.json
  test_static_rules.py            no network imports, gitignore, no remote URLs in web/dist
```

## Shared Interfaces (referenced by all tasks)

```python
# models.py
class Category(StrEnum):
    GROCERIES = "Groceries"; DINING = "Dining"; TRANSIT = "Transit"; CAR_GAS = "Car/Gas"
    SHOPPING = "Shopping"; ENTERTAINMENT = "Entertainment"; SUBSCRIPTIONS = "Subscriptions"
    BILLS = "Bills"; TRAVEL = "Travel"; HEALTH = "Health"; TRANSFERS = "Transfers"
    CARD_PAYMENT = "Card payment"; UNCATEGORIZED = "Uncategorized"

SPENDING_EXCLUDED: frozenset[Category] = frozenset({Category.TRANSFERS, Category.CARD_PAYMENT})

@dataclass(frozen=True, slots=True)
class RawRow:          # parser output: the ONLY fields allowed out of a statement
    row_number: int    # 1-based data row in the source file
    date: datetime.date
    description: str   # unscrubbed; never persisted
    amount_cents: int  # positive = spent
    bank_category: str | None

@dataclass(frozen=True, slots=True)
class CleanTxn:
    id: str
    source: str        # profile name: "amex_ca" | "rogers" | "ofx"
    date: datetime.date
    description: str   # scrubbed
    merchant: str      # merchant_key(description)
    amount_cents: int
    category: Category
```

---

### Task 0: Project scaffold and quality gates

**Files:**
- Create: `pyproject.toml`, `Makefile`, `.gitignore`, `budget.example.toml`, `src/budget/__init__.py`, `tests/conftest.py`, `tests/test_smoke.py`

**Interfaces:**
- Produces: `make check` (ruff + mypy + pytest with the coverage gate), `make thorough` (`HYPOTHESIS_PROFILE=thorough pytest`), `make mutate` (`mutmut run`); the fixtures `tmp_db_path: Path` and `tmp_rules_path: Path` in `conftest.py`.

- [ ] **Step 1:** Run `uv init --package --name budget --python 3.13 .`, then `uv python pin 3.13`. Add runtime deps: `uv add pandas ofxtools fastapi uvicorn`. Add dev deps: `uv add --dev pytest pytest-cov hypothesis pytest-socket httpx mutmut ruff mypy pandas-stubs`.
- [ ] **Step 2: Write `pyproject.toml` tool config.**
  - `[tool.pytest.ini_options] addopts = "--disable-socket --cov=budget --cov-branch --cov-report=term-missing --cov-fail-under=100 --strict-markers"`, `testpaths=["tests"]`
  - `[tool.coverage.report] exclude_also = ['if __name__ == "__main__":']`
  - `[tool.mypy] strict = true`
  - `[tool.ruff.lint] select = ["E","F","I","B","UP","S","SIM","RUF"]`
  - `[tool.mutmut] paths_to_mutate = ["src/budget/"]`
  - `[project.scripts] budget = "budget.cli:main"`
- [ ] **Step 3:** In `tests/conftest.py`, register the Hypothesis profiles `dev` and `thorough` and load `os.environ.get("HYPOTHESIS_PROFILE", "dev")`.
- [ ] **Step 4: Write the failing smoke tests** in `tests/test_smoke.py`:
  - `test_package_has_version`: `assert budget.__version__ == "0.1.0"`
  - `test_network_is_blocked`: `with pytest.raises(pytest_socket.SocketBlockedError): socket.socket()`
- [ ] **Step 5:** Run `uv run pytest`. Expected: FAIL (`__version__` missing).
- [ ] **Step 6:** Add `__version__ = "0.1.0"` to `src/budget/__init__.py`. Write `.gitignore` (also ignoring `web/node_modules/`, `web/dist/`, `web/coverage/`, `web/test-results/`) and `budget.example.toml`, as in Global Constraints. The example config contains `owner_names = ["YOUR NAME"]`, `deny_terms = []`, `db_path = "data/budget.db"`, `rules_path = "data/rules.json"`.
- [ ] **Step 7:** Run `make check`. Expected: PASS, coverage 100%.
- [ ] **Step 8:** Commit: `chore: scaffold project with coverage, mypy, ruff, socket gates`

---

### Task 1: Domain models and money helpers

**Files:**
- Create: `src/budget/models.py`, `src/budget/money.py`
- Test: `tests/test_models.py`, `tests/test_money.py`

**Interfaces:**
- Produces: `Category`, `SPENDING_EXCLUDED`, `RawRow`, `CleanTxn` (exactly as in Shared Interfaces); `parse_amount(text: str) -> int`; `fmt_cents(cents: int) -> str`; `class AmountError(ValueError)`.

- [ ] **Step 1: Write the failing tests.**
  - `test_rawrow_fields_are_whitelist`: `{f.name for f in fields(RawRow)} == {"row_number","date","description","amount_cents","bank_category"}`. This is the P1 tripwire: adding a field fails the test.
  - `test_cleantxn_fields_exact`: same check for `CleanTxn`.
  - `test_models_frozen`: assigning an attribute raises `FrozenInstanceError`.
  - `test_category_values`: parametrized over all 13 spec strings.
  - `test_spending_excluded_exact == {TRANSFERS, CARD_PAYMENT}`
  - `test_parse_amount_table`: parametrized, ≥ 30 cases. Must include:
    - `"12.34"→1234`, `"$1,234.56"→123456`, `" -5.00 "→-500`, `"(7.10)"→-710`
    - `"7.10 CR"→-710`, `"7.10CR"→-710`, `"0"→0`, `"$0.5"→50`, `"1,000"→100000`
    - `"-$12.00"→-1200`, `"$-12.00"→-1200`
  - `test_parse_amount_rejects`: parametrized. Each of `""`, `"abc"`, `"1.234"`, `"1..2"`, `"--1"`, `"(1"`, `"1,23,4.5x"` raises `AmountError`, and `str(err)` does not contain the input.
  - `test_parse_amount_roundtrip` (Hypothesis): for `cents in integers(-10**9, 10**9)`, `parse_amount(fmt_cents(cents)) == cents`.
  - `test_fmt_cents_table`: `0→"$0.00"`, `5→"$0.05"`, `123456→"$1,234.56"`, `-1200→"-$12.00"`.
- [ ] **Step 2:** Run `uv run pytest tests/test_models.py tests/test_money.py -v`. Expected: FAIL (ImportError).
- [ ] **Step 3:** Implement `models.py`. Implement `money.py`:
  - one anchored regex, `^\(?-?\$?-?[\d,]+(\.\d{1,2})?\)?(\s?CR)?$`, after `strip()` and `upper()`
  - validate that the comma grouping is groups of 3
  - convert through `Decimal`, never `float`
  - the error message is exactly `"invalid amount"`
- [ ] **Step 4:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 5:** Commit: `feat: add domain models and money parsing`

---

### Task 2: Test factories and canaries

**Files:**
- Create: `tests/factories.py`
- Test: `tests/test_factories.py`

**Interfaces:**
- Produces (test-only):
  - `luhn_card(rng: random.Random, length: int = 16) -> str`
  - `CANARIES: dict[str, str]`, with keys `name`, `card`, `email`, `phone`, `postal`, `address`, `ref`:
    - `name = "QZXCANARY VLMTEST"`, `card = "4539 1488 0343 6467"`, `email = "canary.qzx@example.com"`, `phone = "416-555-0199"`
    - `postal = "M5V 3L9"`, `address = "77 QZXCANARY STREET"`, `ref = "8800112233"`
  - `amex_csv(rows: list[FakeTxn], *, inject_canaries: bool = True) -> bytes`
  - `rogers_csv(rows: list[FakeTxn], *, inject_canaries: bool = True, pending: int = 0) -> bytes`
  - `ofx_file(rows: list[FakeTxn], org: str = "ROGERS BANK") -> bytes`
  - `fake_txns: SearchStrategy[list[FakeTxn]]` (Hypothesis), where `@dataclass FakeTxn(date: date, merchant: str, amount_cents: int, category_hint: str | None)`

  Factories put the canaries into **every** non-whitelisted column (cardmember, card number, address, postal code, reference). They also put them into some descriptions as P2P lines.

- [ ] **Step 1:** Write the failing tests:
  - `test_luhn_card_valid_1000_seeds`: a reference Luhn check written inline in the test, over seeds 0–999
  - `test_canary_card_is_luhn_valid`
  - `test_amex_csv_header_matches_profile_columns`
  - `test_rogers_csv_has_pending_rows`
  - `test_every_canary_present_in_generated_csv`: it's a factory bug if the canaries are missing
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement `tests/factories.py`. Headers are the ones assumed in Task 5's profiles.
- [ ] **Step 3:** Run `uv run pytest tests/test_factories.py -v`. Expected: PASS.
- [ ] **Step 4:** Commit: `test: add synthetic statement factories with PII canaries`

---

### Task 3: PII leak guard

**Files:**
- Create: `src/budget/privacy/__init__.py`, `src/budget/privacy/guard.py`
- Test: `tests/privacy/test_guard.py`

**Interfaces:**
- Produces:
  - `luhn_valid(digits: str) -> bool`: digits only. False if the length is outside 13–19.
  - `@dataclass(frozen=True) PiiHit(kind: Literal["card","digits","email","phone","postal","name"])`
  - `find_pii(text: str, names: Sequence[str]) -> list[PiiHit]`: `names` = owner_names + deny_terms, matched case-insensitively on word boundaries. Names shorter than 2 chars are ignored.
  - `class PiiLeakError(Exception)` with `__init__(self, row_number: int, kinds: list[str])`. Message: `f"PII detected in row {row_number}: {', '.join(sorted(kinds))}"`.

- [ ] **Step 1: Write the failing tests**, about 120 cases in total:
  - `test_luhn_known_valid`: parametrized over 10 published test PANs (Visa, MC, Amex 15-digit)
  - `test_luhn_known_invalid`: each of those with one digit changed
  - `test_luhn_length_bounds`: 12 and 20 digits → False
  - `test_luhn_property` (Hypothesis): `luhn_valid(luhn_card(rng, n))` is True for every n in 13..19; changing any single digit makes it False
  - `test_find_pii_detects`, parametrized, at least 40 strings, each with its expected kind:
    - spaced, dashed and plain card numbers
    - `"x@y.ca"`
    - `"(416) 555-0199"`, `"+1 416 555 0199"`
    - `"m5v3l9"`, `"123456"`
    - an owner name in mixed case
  - `test_find_pii_clean`, parametrized, at least 40 real-looking merchant strings: `"COSTCO WHOLESALE #535"`, `"UBER* EATS"`, `"AMAZON.CA [CARD]"`, `"TIM HORTONS 1234"`, `"PRESTO ETIK"`, `"E-TRANSFER [PERSON]"` → `[]`
  - `test_guard_flags_owner_name_case_insensitive`: names `["Shivam Kaushik"]`, text `"PAYPAL *SHIVAM KAUSHIK"` → `[PiiHit("name")]`; a partial word `"SHIVAMX"` → no hit
  - `test_short_names_ignored`: names `["K"]` → no hit on `"KFC"`
  - `test_pii_leak_error_message_has_no_value`: the message equals the exact format above and contains no digits other than the row number
  - `test_find_pii_never_raises` (Hypothesis): over `text()` with full unicode, the result is always a `list`
- [ ] **Step 2:** Run `uv run pytest tests/privacy/test_guard.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Patterns, in order:
    - card: `(?:\d[ -]?){13,19}`, Luhn-checked after removing separators
    - digits: `\d{6,}`
    - email: `[^\s@]+@[^\s@]+\.[^\s@]+`
    - phone: NANP with optional `+1`, parentheses, and space/dot/dash separators
    - postal: `\b[A-Z]\d[A-Z][ -]?\d[A-Z]\d\b`, case-insensitive
    - name: `\b` + `re.escape(name)` + `\b`, case-insensitive
  - Return each kind at most once.
- [ ] **Step 4:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 5:** Commit: `feat: add PII leak guard with Luhn check`

---

### Task 4: Description scrubber

**Files:**
- Create: `src/budget/privacy/scrub.py`
- Test: `tests/privacy/test_scrub.py`, `tests/privacy/scrub_cases.py` (a data table of `(input, names, expected_output, expected_kinds)`)

**Interfaces:**
- Consumes: `find_pii` (Task 3), used only in property tests.
- Produces: `@dataclass(frozen=True) ScrubResult(text: str, removed: frozenset[str])`, where `removed` holds the PII kinds; and `scrub(desc: str, names: Sequence[str]) -> ScrubResult`.
- The order of operations is fixed:
  1. If the uppercased text contains a P2P keyword, return `ScrubResult("E-TRANSFER [PERSON]", {"person"})` immediately.
  2. Otherwise, in this order: masked card `[X*]{2,}[ -]?\d{2,4}` → `[CARD]`; card (Luhn-valid) → `[CARD]`; email → `[EMAIL]`; phone → `[PHONE]`; postal → `[POSTAL]`; digit run ≥ 6 → `[NUM]`; each name → `[PERSON]`.
  3. Uppercase and collapse whitespace.

  Kind strings: `card`, `email`, `phone`, `postal`, `digits`, `person`.

- [ ] **Step 1: Write the failing tests.**
  - **Table** (`test_scrub_table`), at least 150 rows in `scrub_cases.py`, covering:
    - every P2P keyword spelling and case
    - masked cards `XXXX1234`, `****-1234`, `xx 99`
    - full cards: 15-digit Amex, 16-digit Visa/MC, spaced and dashed
    - a non-Luhn 16-digit number → `[NUM]` (not `[CARD]`)
    - store numbers `#535` and 4-digit codes, which are kept
    - emails, phones in 5 formats, postal codes with and without a space
    - several PII items in one string
    - unicode merchant names (`"CAFÉ ÉTÉ"` → `"CAFÉ ÉTÉ"`)
    - empty string → `""`
    - whitespace only → `""`
    - the bracket tokens themselves, which are left as they are
  - `test_owner_name_inside_merchant`: `scrub("PAYPAL *Shivam K", ["Shivam"]).text == "PAYPAL *[PERSON] K"`
  - **Property tests** (Hypothesis, built from `text()` interleaved with generated PII):
    - `test_scrub_output_passes_guard`: `find_pii(scrub(x, names).text, names) == []`. This is the core privacy property.
    - `test_scrub_idempotent`: `scrub(scrub(x).text).text == scrub(x).text`
    - `test_scrub_never_raises_and_returns_upper`
    - `test_scrub_removed_kinds_match`: when you inject a kind, it appears in `removed`
    - `test_scrub_keeps_plain_merchant`: words from `[A-Z]{3,10}` joined by spaces, with no PII, come out unchanged
  - `test_scrub_on_all_canaries`: none of the `CANARIES` values survives scrubbing
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement `scrub` exactly in the order above. Reuse the patterns from `guard.py`: import them, don't duplicate them.
- [ ] **Step 4:** Run `make thorough` on this file (5,000 examples per property). Expected: PASS. Then run `make check`. Expected: 100%.
- [ ] **Step 5:** Commit: `feat: add description scrubber`

---

### Task 5: Bank profiles and CSV parser

**Files:**
- Create: `src/budget/parsers/__init__.py`, `errors.py`, `profiles.py`, `profiles/amex_ca.toml`, `profiles/rogers.toml`, `csv_parser.py`
- Test: `tests/parsers/test_profiles.py`, `tests/parsers/test_csv_parser.py`

**Interfaces:**
- Produces:
  - `class ParseError(Exception)` with `__init__(self, row_number: int, column: str)`. Message: `f"could not parse {column} in row {row_number}"`.
  - `class UnknownFormatError(Exception)`.
  - `@dataclass(frozen=True) Profile` with fields: `name: str`, `encoding: str`, `skip_lines: int`, `date_column: str`, `date_format: str`, `description_column: str`, `amount_column: str`, `charge_sign: Literal[1,-1]`, `category_column: str | None`, `status_column: str | None`, `skip_statuses: frozenset[str]`.
  - `load_profiles() -> list[Profile]`: reads the packaged `profiles/*.toml` with `tomllib` and `importlib.resources`.
  - `parse_csv(data: bytes, profile: Profile) -> tuple[list[RawRow], int]`: returns the rows and the number of skipped pending rows.

- [ ] **Step 1: Confirm the real headers (manual, user).**
  - Export one Amex CSV and one Rogers CSV.
  - Copy **only the header line** of each into the matching profile.
  - Note the date format and the sign of charges vs payments.
  - Don't copy any data rows into the repo.

  Assumed defaults, to be corrected against the real header:
  - **amex_ca:**
    - `date_column="Date"`, `date_format="%d %b. %Y"`
    - `description_column="Description"`, `amount_column="Amount"`, `charge_sign=1`
    - no category or status column
    - `skip_lines=0`, `encoding="utf-8-sig"`
  - **rogers:**
    - `date_column="Date"`, `date_format="%Y-%m-%d"`
    - `description_column="Merchant Name"`, `amount_column="Amount"`, `charge_sign=1`
    - `category_column="Merchant Category Description"`
    - `status_column="Activity Status"`, `skip_statuses=["PENDING"]`

  Update `tests/factories.py` to the confirmed headers.
- [ ] **Step 2: Write the failing tests.**
  - `test_load_profiles_names == {"amex_ca","rogers"}`
  - `test_profile_toml_rejects_unknown_keys`: a stray key in a TOML string → `ValueError`
  - `test_parse_amex_basic` and `test_parse_rogers_basic`: factory input → expected `RawRow` values
  - `test_parse_skips_pending_and_counts`: `rogers_csv(rows, pending=3)` → the second return value is `3`
  - `test_charge_sign_negative_profile`: a profile with `charge_sign=-1` flips the amounts
  - `test_rawrow_never_contains_canary`: the canaries are in non-whitelisted columns; assert no canary appears in `repr()` of any returned row. This works because the P2P canaries are in descriptions only, before scrubbing, so the test checks the non-description fields: `bank_category`, `date`, `amount`.
  - `test_bad_amount_error_has_row_not_value`: row 4 has amount `"abc"` → `ParseError` whose message is `"could not parse Amount in row 4"`
  - `test_bad_date_error`
  - `test_missing_column_raises_unknown_format`
  - `test_bom_and_crlf_handled`
  - `test_empty_file_returns_empty`
  - `test_skip_lines_preamble`
  - `test_blank_trailing_lines_ignored`
  - **Property** `test_csv_roundtrip` (Hypothesis, `fake_txns`): for both profiles, the parsed `amount_cents` and dates equal the generated ones, in order, and `sum()` matches.
- [ ] **Step 3:** Run them. Expected: FAIL.
- [ ] **Step 4: Implement.**
  - Decode with the profile's encoding, using `errors="strict"`.
  - Skip `skip_lines`, then use `csv.DictReader`.
  - Read only the declared columns into locals.
  - Wrap any `AmountError`/`ValueError` as `ParseError(row, column)` with `from None`, so the original message isn't chained.
- [ ] **Step 5:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 6:** Commit: `feat: add TOML bank profiles and CSV parser`

---

### Task 6: OFX parser

**Files:**
- Create: `src/budget/parsers/ofx_parser.py`
- Test: `tests/parsers/test_ofx_parser.py`

**Interfaces:**
- Produces `parse_ofx(data: bytes) -> tuple[str, list[RawRow]]`, which returns `(source, rows)`:
  - `source`: `"rogers"` if `ORG` contains `ROGERS`; `"amex_ca"` if it contains `AMEX` or `AMERICAN EXPRESS`; otherwise `"ofx"`
  - `amount_cents = -round(TRNAMT * 100)`, because credit card OFX shows charges as negative
  - `description = NAME` only. `MEMO`, `ACCTID` and `FITID` are never read.
  - `bank_category = None`
  - Malformed input → `ParseError(0, "OFX")`

- [ ] **Step 1:** Write the failing tests:
  - `test_ofx_rogers_source`, `test_ofx_amex_source`, `test_ofx_unknown_org_source`
  - `test_ofx_amount_sign`
  - `test_ofx_ignores_memo_and_acctid`: the canary is placed in MEMO and ACCTID, and no row's `repr` contains it
  - `test_ofx_malformed_raises_parse_error`, `test_ofx_empty_banktranlist`
  - property `test_ofx_roundtrip`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement with `ofxtools.Parser.OFXTree`, and convert dates to `date`.
- [ ] **Step 4:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 5:** Commit: `feat: add OFX parser`

---

### Task 7: Format detection

**Files:**
- Create: `src/budget/parsers/detect.py`
- Test: `tests/parsers/test_detect.py`

**Interfaces:**
- Produces `parse_any(data: bytes, profiles: list[Profile]) -> tuple[str, list[RawRow], int]`, which returns `(source, rows, skipped_pending)`. Detection:
  - If the first 512 bytes contain `OFXHEADER` or `<OFX>`, case-insensitive, use OFX.
  - Otherwise, the first profile whose required columns (`date`, `description`, `amount`) are all in the header row (after `skip_lines`).
  - If nothing matches → `UnknownFormatError("unrecognized statement format; expected one of: amex_ca, rogers, ofx")`.

- [ ] **Step 1:** Write the failing tests:
  - `test_detect_amex`, `test_detect_rogers`, `test_detect_ofx`, `test_detect_qfx_lowercase_tag`
  - `test_header_mismatch_raises_unknown_format`: a header with one column renamed; assert the exact message and that no file content is in it
  - `test_binary_garbage_raises_unknown_format`: random bytes (Hypothesis) never raise anything else
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement. Undecodable bytes → `UnknownFormatError`.
- [ ] **Step 3:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add statement format detection`

---

### Task 8: Merchant key and categorizer

**Files:**
- Create: `src/budget/categorize/__init__.py`, `merchant.py`, `defaults.py`, `rules.py`
- Test: `tests/categorize/test_merchant.py`, `tests/categorize/test_rules.py`

**Interfaces:**
- Produces:
  - `merchant_key(desc: str) -> str`:
    - remove bracket tokens `\[[A-Z]+\]`
    - remove `#\S*`
    - remove standalone digit groups
    - replace `*` with a space
    - drop a trailing province code (`AB BC MB NB NL NS NT NU ON PE QC SK YT`)
    - collapse spaces and keep the first 3 words
    - if the result is empty, use `"UNKNOWN"`
  - `DEFAULT_RULES: list[tuple[re.Pattern[str], Category]]`. Patterns, first match wins:
    - `E-TRANSFER \[PERSON\]` → Transfers
    - `PAYMENT.*THANK|THANK YOU.*PAYMENT|PAIEMENT` → Card payment
    - then the groups for Groceries, Dining (`UBER EATS` before Transit's `UBER`), Transit, Car/Gas, Subscriptions, Shopping, Entertainment and Bills, from the earlier research list
  - `BANK_CATEGORY_MAP: list[tuple[str, Category]]`: keyword lists from the spec, matched lowercase as substrings:
    - `grocer`→Groceries
    - `restaurant`/`fast food`/`eating`→Dining
    - `transit`/`transportation`/`taxi`→Transit
    - `gas`/`service station`/`automotive`/`parking`→Car/Gas
    - `airline`/`hotel`/`travel`/`lodging`→Travel
    - `pharmac`/`drug`/`medical`/`dental`→Health
    - `utilit`/`telecom`/`cable`→Bills
    - `entertainment`/`theat`/`recreation`→Entertainment
  - `load_user_rules(path: Path) -> dict[str, Category]`: a missing file → `{}`; invalid JSON or an unknown category → `ValueError("invalid rules file")`
  - `save_user_rule(path: Path, merchant: str, category: Category) -> None`: atomic write (temp file + `os.replace`); creates the parent dir
  - `categorize(desc: str, merchant: str, bank_category: str | None, user_rules: Mapping[str, Category]) -> Category`

- [ ] **Step 1: Write the failing tests.**
  - `test_merchant_key_table`, at least 60 cases:
    - `"UBER* EATS"→"UBER EATS"`, `"UBER* TRIP HELP.UBER.COM"→"UBER TRIP HELP.UBER.COM"`
    - `"COSTCO WHOLESALE #535 TORONTO ON"→"COSTCO WHOLESALE TORONTO"`
    - `"AMAZON.CA [CARD]"→"AMAZON.CA"`, `"[NUM]"→"UNKNOWN"`, `"TIM HORTONS 1234"→"TIM HORTONS"`
  - property: `merchant_key` is idempotent, never empty, and at most 3 words
  - `test_default_rules_table`, at least 80 cases, one or more per category:
    - `"UBER EATS TORONTO"→Dining` and `"UBER TRIP"→Transit`
    - `"PAYMENT RECEIVED - THANK YOU"→Card payment`
    - `"E-TRANSFER [PERSON]"→Transfers`
    - an unknown merchant → Uncategorized
  - `test_user_rule_beats_default`: user `{"COSTCO WHOLESALE": SHOPPING}` → Shopping
  - `test_bank_category_fallback`: parametrized over the map
  - `test_bank_category_unknown_string → Uncategorized`
  - `test_save_then_load_roundtrip`, `test_load_missing_file_empty`, `test_load_invalid_json_raises`, `test_load_unknown_category_raises`
  - `test_save_is_atomic`: monkeypatch `os.replace` to raise; the original file is unchanged
  - property `test_categorize_total`: any `text()` returns a `Category` and never raises
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add merchant normalization and rule categorizer`

---

### Task 9: Transaction ids and SQLite store

**Files:**
- Create: `src/budget/ids.py`, `src/budget/store/__init__.py`, `src/budget/store/db.py`
- Test: `tests/test_ids.py`, `tests/store/test_db.py`

**Interfaces:**
- Produces:
  - `make_txn_id(source: str, date: date, amount_cents: int, description: str, occurrence: int) -> str`: the first 32 hex characters of the SHA-256 of `"\x1f".join([...])`
  - `assign_ids(source: str, items: list[tuple[date, int, str]]) -> list[str]`: the occurrence counter is per identical tuple, in input order
  - `connect(path: Path) -> sqlite3.Connection`:
    - creates the parent dir
    - sets `PRAGMA journal_mode=DELETE`, `PRAGMA secure_delete=ON`, `PRAGMA foreign_keys=ON`
    - creates table `txns(id TEXT PRIMARY KEY, source TEXT NOT NULL, date TEXT NOT NULL, description TEXT NOT NULL, merchant TEXT NOT NULL, amount_cents INTEGER NOT NULL, category TEXT NOT NULL)` and an index on `(source, date)`
    - creates the file with mode `0o600`
  - `insert_txns(conn, txns: Sequence[CleanTxn]) -> tuple[int, int]`: returns `(added, skipped_duplicates)`; one transaction, `INSERT OR IGNORE`
  - `fetch_txns(conn) -> list[CleanTxn]`, ordered by date and id
  - `set_category(conn, merchant: str, category: Category) -> int`: returns the number of rows updated
  - `uncategorized_merchants(conn) -> list[tuple[str, int]]`: merchant and count, by count descending then merchant
  - `has_rows_in_range(conn, source: str, start: date, end: date) -> bool`

- [ ] **Step 1: Write the failing tests.**
  - `test_txn_id_stable`: the same input gives the same id; the value is pinned as a literal in the test, so a change to the hash recipe fails it
  - `test_txn_id_changes_per_field`: parametrized over the 5 fields
  - `test_identical_rows_in_one_file_both_kept`: `assign_ids` on two identical tuples gives 2 distinct ids; inserting both → `(2, 0)`; inserting again → `(0, 2)`
  - property `test_reimport_adds_zero`: for any `fake_txns`, a second insert adds 0
  - `test_pragmas_set`: query `PRAGMA journal_mode` → `"delete"` and `secure_delete` → `1`
  - `test_db_file_mode_0600`
  - `test_fetch_roundtrip_types`: `date` and `Category` are restored
  - `test_set_category_updates_all_rows_for_merchant`
  - `test_uncategorized_merchants_order`
  - `test_has_rows_in_range` with boundary dates inclusive
  - `test_insert_is_atomic`: monkeypatch it to fail mid-batch → 0 rows persist
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add transaction ids and SQLite store`

---

### Task 10: Config and import pipeline

**Files:**
- Create: `src/budget/config.py`, `src/budget/pipeline.py`
- Test: `tests/test_config.py`, `tests/test_pipeline.py`, `tests/test_e2e_privacy.py`

**Interfaces:**
- Consumes: `parse_any` (T7), `scrub` (T4), `find_pii`/`PiiLeakError` (T3), `merchant_key`/`categorize`/`load_user_rules` (T8), `assign_ids`/`insert_txns`/`has_rows_in_range` (T9).
- Produces:
  - `@dataclass(frozen=True) Config(owner_names: tuple[str,...], deny_terms: tuple[str,...], db_path: Path, rules_path: Path)`
  - `load_config(path: Path) -> Config`. Raises `ConfigError` if the file is missing, if `owner_names` is empty, or if there's an unknown key. Relative paths resolve against the config file's directory.
  - `@dataclass(frozen=True) RowChange(row_number: int, cleaned: str, removed: frozenset[str])`
  - `@dataclass(frozen=True) ImportReport(source: str, parsed: int, added: int, skipped_duplicates: int, skipped_pending: int, overlap: bool, changes: tuple[RowChange, ...], uncategorized: int)`
  - `import_bytes(data: bytes, conn: sqlite3.Connection, cfg: Config) -> ImportReport`. Order:
    1. parse
    2. scrub every row
    3. guard every row; on the **first** hit raise `PiiLeakError` before any write
    4. categorize
    5. compute `overlap` (before the insert)
    6. assign ids
    7. insert
  - The function never writes `data` anywhere.

- [ ] **Step 1: Write the failing tests.**
  - Config:
    - `test_load_config_ok`, `test_missing_config_raises`, `test_empty_owner_names_raises`
    - `test_unknown_key_raises`, `test_relative_paths_resolved`
  - Pipeline:
    - `test_import_amex_counts`, `test_import_rogers_skips_pending`
    - `test_report_changes_have_no_original_text`: every `RowChange.cleaned` passes `find_pii`
    - `test_overlap_flag_when_same_source_range_exists`
    - `test_parse_error_writes_nothing`: row count before == after
    - `test_guard_hit_writes_nothing`: monkeypatch `scrub` to the identity function, so the guard must catch the canary; assert `PiiLeakError` and 0 rows
    - `test_user_rules_applied_on_import`
    - `test_uncategorized_count`
  - **E2E privacy** (`test_e2e_privacy.py`), the key acceptance test:
    - `test_no_canary_anywhere_after_import`: import an Amex CSV, a Rogers CSV and an OFX file, all built with every canary injected, into a tmp DB. Then:
      - read the raw bytes of the `.db` file and every file in its directory
      - read every value from `fetch_txns`
      - capture all output with `capsys` and `caplog`
      - assert that none of the 7 `CANARIES` (and their digit-only forms) appears anywhere, case-insensitive
    - `test_no_canary_property` (Hypothesis, `max_examples` from the profile): the same, over random `fake_txns`
    - `test_statement_file_not_copied`: snapshot the tmp dir tree before and after the import; only the `.db` file is new
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make thorough` on `test_e2e_privacy.py`. Expected: PASS. Then run `make check`. Expected: 100%.
- [ ] **Step 4:** Commit: `feat: add config and privacy-guarded import pipeline`

---

### Task 11: Analytics

**Files:**
- Create: `src/budget/analytics.py`
- Test: `tests/test_analytics.py`

**Interfaces:**
- Consumes: `CleanTxn`, `SPENDING_EXCLUDED`.
- Produces (all DataFrame money columns are `int64` cents):
  - `to_frame(txns: Sequence[CleanTxn]) -> pd.DataFrame` with columns `date` (datetime64), `month` (`"YYYY-MM"` str), `description`, `merchant`, `amount_cents`, `category` (str), `source`. An empty input → an empty frame with these columns.
  - `spending(df) -> pd.DataFrame`: removes `SPENDING_EXCLUDED` rows.
  - `monthly_by_category(df) -> pd.DataFrame`: index is `month` sorted ascending, columns are categories, values are the sum of cents, gaps are 0. Uses `spending()`.
  - `compare_to_baseline(df, month: str, window: int = 3) -> pd.DataFrame` with columns `category, current_cents, baseline_cents, delta_pct`:
    - the baseline is the mean of up to `window` earlier months **that have any spending**, rounded half-up to whole cents
    - `delta_pct` is `None` when the baseline is 0, otherwise `round((cur - base) / base * 100)`
    - sorted by `current_cents` descending
  - `top_merchants(df, month: str | None = None, n: int = 10) -> pd.DataFrame` with columns `merchant, total_cents, count`.
  - `recurring(df) -> pd.DataFrame` with columns `merchant, typical_cents, cadence, last_date`. Thresholds are from spec §8; `typical_cents` is the median.
  - `spikes(df, month: str) -> pd.DataFrame`: rows of `compare_to_baseline` where `current ≥ base * 1.30` **and** `current - base ≥ 5000`.

- [ ] **Step 1: Write the failing tests.** Every expected value is hand-computed in the test.
  - `test_to_frame_empty_has_columns`
  - `test_spending_excludes_transfers_and_payments`
  - `test_monthly_by_category_values`: a 3-month fixture with sums pinned
  - `test_baseline_skips_empty_months`, `test_baseline_partial_window` (only 1 prior month), `test_baseline_zero_delta_none`, `test_baseline_rounding_half_up`
  - `test_top_merchants_month_filter`, `test_top_merchants_n`
  - `test_recurring_monthly_netflix`
  - `test_recurring_weekly`, `test_recurring_yearly`
  - `test_recurring_rejects_two_occurrences`
  - `test_recurring_rejects_amount_variance_over_10pct`
  - `test_recurring_rejects_irregular_gaps`
  - `test_spikes_both_thresholds`, parametrized:
    - +30% and +$50 → spike
    - +29% → no spike
    - +100% but +$20 → no spike
  - properties (Hypothesis over `fake_txns`):
    - `test_monthly_total_equals_spending_sum`
    - `test_excluded_categories_never_in_monthly`
    - `test_baseline_never_negative_when_all_spend_positive`
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add spending analytics`

---

### Task 12: Insights

**Files:**
- Create: `src/budget/insights.py`
- Test: `tests/test_insights.py`

**Interfaces:**
- Consumes: `compare_to_baseline`, `spikes`, `top_merchants`, `recurring`, `fmt_cents`.
- Produces:
  - `@dataclass(frozen=True) Insight(kind: Literal["spike","driver","recurring"], text: str)`
  - `build_insights(df, month: str) -> list[Insight]`, in this order:
    - one spike line per spike, with the copy exactly as in spec §8
    - a driver line for that category's top merchant in `month`
    - one recurring line if any recurring charges exist. Its monthly-equivalent total is weekly × 52/12, monthly × 1 and yearly ÷ 12, rounded to cents.

- [ ] **Step 1:** Write the failing tests:
  - `test_spike_copy_exact`: assert the full string, e.g. `"Dining is $410.00 this month, 38% above your 3-month average ($297.10)."`
  - `test_driver_copy_exact`
  - `test_recurring_copy_exact_and_monthly_equivalent`
  - `test_no_insights_on_flat_month == []`
  - `test_empty_df == []`
  - `test_order_spike_then_driver_then_recurring`
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add rule-based insights`

---

### Task 13: CLI

**Files:**
- Create: `src/budget/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `load_config`, `connect`, `import_bytes`, `fetch_txns`, `to_frame`, `build_insights`, `uncategorized_merchants`, `set_category`, `save_user_rule`.
- Produces `main(argv: list[str] | None = None) -> int`, with exit codes `0` for OK, `1` for a user error, and `2` for a privacy abort. Global option `--config PATH` (default `budget.toml`).
  - `import FILE...`:
    - prints one report line per file: `"{source}: {added} added, {dup} duplicates, {pending} pending skipped, {unc} uncategorized"`
    - on overlap, prints `"warning: {source} already has transactions in this date range (possible CSV+OFX double import)"`
    - prints each `RowChange` as `"  row {n}: {cleaned}  [removed: {kinds}]"`
    - ends with `"You can now delete the original statement file(s)."`
    - `PiiLeakError` → prints its message and exits 2
    - `ParseError`/`UnknownFormatError`/`ConfigError` → prints `"error: "` plus the message and exits 1
  - `review`: for each uncategorized merchant, prints `"{merchant} ({count}x)"` and a numbered list of categories, then reads `input()`:
    - a number → `set_category` + `save_user_rule`
    - `s` → skip
    - `q` → stop
    - anything else → re-prompt
  - `summary [--month YYYY-MM]`: the default month is the latest month in the DB. Prints the month's totals by category, then each insight. An empty DB prints `"No transactions yet. Run: budget import FILE"`.
  - `dashboard` is **not** part of this task. Task 14 adds it once `budget.api` exists.

- [ ] **Step 1:** Write the failing tests. Use `capsys` and `monkeypatch` for `input` and `subprocess.run`.
  - `test_import_success_output_exact`
  - `test_import_prints_overlap_warning`
  - `test_import_privacy_abort_exit_2_no_value_printed`
  - `test_import_unknown_format_exit_1`
  - `test_import_missing_config_exit_1`
  - `test_import_missing_file_exit_1`
  - `test_review_assigns_and_persists_rule`, `test_review_skip_and_quit`, `test_review_invalid_input_reprompts`
  - `test_summary_default_latest_month`, `test_summary_explicit_month`, `test_summary_empty_db`, `test_summary_bad_month_format_exit_1`
  - `test_no_args_prints_help_exit_1`
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement with `argparse` subparsers.
- [ ] **Step 3:** Run `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add budget CLI`

---

### Task 14: Local JSON API and `budget dashboard`

**Files:**
- Create: `src/budget/api/__init__.py`, `src/budget/api/views.py`, `src/budget/api/routes.py`, `src/budget/api/security.py`
- Modify: `src/budget/cli.py` (add the `dashboard` subcommand)
- Test: `tests/api/test_views.py`, `tests/api/test_routes.py`, `tests/api/test_security.py`, `tests/contract/test_api_contract.py`, `tests/test_cli.py` (dashboard cases)

**Interfaces:**
- Consumes: the analytics functions (T11), `build_insights` (T12), the store functions (T9), `save_user_rule` (T8), `load_config` (T10).
- Produces:
  - Constants: `HOST: Final = "127.0.0.1"`, `PORT: Final = 8765`
  - `create_app(cfg: Config, static_dir: Path | None, dev: bool = False) -> FastAPI`. When `static_dir` exists, it's mounted at `/`, and `index.html` is served for unknown non-`/api` paths.
  - `serve(cfg: Config, static_dir: Path, dev: bool = False) -> None`, which calls `uvicorn.run(create_app(...), host=HOST, port=PORT, log_level="warning", access_log=False)`
  - `views.py`, pure functions that return plain dicts (JSON-ready, money as int cents):
    - `months(df) -> list[str]`: newest first
    - `overview(df, month) -> {"month", "total_cents", "vs_baseline_pct": int|None, "by_category": [{"category","current_cents","baseline_cents","delta_pct"}], "insights": [{"kind","text"}]}`
    - `trends(df) -> {"months": [...], "series": [{"category", "values_cents": [...]}]}`
    - `merchants(df, month, category: str | None) -> [{"merchant","total_cents","count"}]`
    - `subscriptions(df) -> [{"merchant","typical_cents","cadence","last_date"}]`
    - `review_queue(conn) -> [{"merchant","count"}]`
    - `apply_review(conn, rules_path, merchant, category) -> {"updated": int}`
  - Routes (all `GET` unless noted):
    - `/api/categories`, `/api/months`, `/api/overview?month=`, `/api/trends`, `/api/merchants?month=&category=`, `/api/subscriptions`, `/api/review`
    - `POST /api/review`, with body `{"merchant": str, "category": str}`
    - an unknown category → 422
    - a bad `month` (not `YYYY-MM`) → 422
    - an empty DB → `months=[]` and `overview` → 404 `{"detail":"no data"}`
  - `security.py`:
    - `add_security(app, dev: bool) -> None` adds `TrustedHostMiddleware`, the origin + content-type check for non-GET requests (403 on failure), and the headers from Global Constraints
    - no CORS middleware unless `dev`; when `dev`, only `http://localhost:5173` is allowed
  - CLI `dashboard [--dev]`:
    - errors `"error: web app not built. Run: make web-build"` (exit 1) if `web/dist/index.html` is missing
    - otherwise prints `"Budget running at http://127.0.0.1:8765"`, opens the browser with `webbrowser.open`, and calls `serve`

- [ ] **Step 1: Write the failing tests.**
  - Views: `test_months_newest_first`, `test_overview_values`, `test_overview_no_baseline_pct_none`, `test_trends_shape_and_zero_fill`, `test_merchants_category_filter`, `test_subscriptions_shape`, `test_apply_review_updates_db_and_rules`.
  - Routes (`TestClient` with a seeded tmp DB):
    - one success test per route with the exact JSON pinned
    - `test_overview_bad_month_422`, `test_overview_empty_db_404`
    - `test_post_review_unknown_category_422`, `test_post_review_ok_recategorizes`
    - `test_spa_fallback_serves_index`, `test_api_unknown_route_404_not_index`
  - Security:
    - `test_rejects_foreign_host_header` (`Host: evil.com` → 400)
    - `test_post_rejects_foreign_origin_403`, `test_post_rejects_form_content_type_403`
    - `test_post_allows_no_origin`, `test_security_headers_on_every_response` (parametrized over the routes)
    - `test_no_cors_headers_without_dev`, `test_dev_cors_only_vite_origin`
    - `test_host_constant_is_loopback`
    - `test_serve_passes_loopback_host`: monkeypatch `uvicorn.run` and assert `host="127.0.0.1"`, `access_log=False`
  - **Contract** (`test_api_contract.py`):
    - seed a fixed synthetic DB and call every GET route
    - compare each response to `web/src/api/__fixtures__/<route>.json` (sorted keys, 2-space indent)
    - **fail on any difference**, unless `UPDATE_FIXTURES=1` is set, in which case write the file
    - the fixtures go through `find_pii` and must contain no canary
  - CLI:
    - `test_dashboard_missing_build_exit_1`
    - `test_dashboard_calls_serve_and_opens_browser`, with `serve` and `webbrowser.open` monkeypatched
    - `test_dashboard_dev_flag_enables_dev_cors`
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement. Keep `routes.py` free of logic; computation lives in `views.py`.
- [ ] **Step 3:** Run `UPDATE_FIXTURES=1 uv run pytest tests/contract`, then `make check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat: add loopback-only JSON API, contract fixtures and dashboard command`

---

### Task 15: Web scaffold, quality gates and design direction

**Files:**
- Create: `web/package.json`, `web/tsconfig.json`, `web/vite.config.ts`, `web/vitest.config.ts`, `web/playwright.config.ts`, `web/eslint.config.js`, `web/index.html`, `web/src/main.tsx`, `web/src/App.tsx`, `web/src/test/setup.ts`, `web/DESIGN.md`
- Modify: `Makefile` (add `web-check: cd web && pnpm check`, `web-build: cd web && pnpm build`, `e2e: cd web && pnpm e2e`)
- Test: `web/src/App.test.tsx`

**Interfaces:**
- Produces:
  - `pnpm check`, `pnpm build` (output to `web/dist`), `pnpm e2e`
  - `<App />`, which renders a `<main>` with the heading `"Budget"`
  - `web/DESIGN.md`: the design contract that Tasks 16–19 follow

- [ ] **Step 1: Set the design direction.**
  - Invoke `impeccable:impeccable` (the direction/shape step) with this brief:
    - a personal, private 3D budgeting app
    - the hero is a "spending city" of category towers, with a month scrubber
    - secondary 2D panels hold the insights and tables
    - mood: calm, premium, trustworthy; dark and light themes
  - Then invoke `dataviz` for the category palette, which must be validated for both themes and for colour-blind safety.
  - Record in `web/DESIGN.md`:
    - type scale and fonts (must exist on `@fontsource`)
    - colour tokens, including 13 category colours
    - spacing, radii and elevation
    - the motion vocabulary: durations, easings, and what animates vs what doesn't (from `ecc:motion-foundations` / `emil-design-eng`)
    - the 3D scene art direction: materials, lighting, camera angle, tower spacing
  - **The user reviews `DESIGN.md` before Task 18 starts.**
- [ ] **Step 2: Scaffold.**
  - Run `pnpm create vite web --template react-ts`, then add the deps from the Tech Stack.
  - `vitest.config.ts`:
    - `environment: "jsdom"`
    - `coverage: {provider:"v8", include:["src/**"], exclude:["src/main.tsx","src/**/*.test.*","src/test/**","src/api/__fixtures__/**"], thresholds:{lines:100,branches:100,functions:100,statements:100}}`
  - `tsconfig`: `"strict": true, "noUncheckedIndexedAccess": true`
  - `package.json` scripts:
    - `check`: `tsc --noEmit && eslint . && vitest run --coverage`
    - `e2e`: `playwright test`
  - `vite.config.ts`: dev server proxy `/api` → `http://127.0.0.1:8765`, and `server.host: "127.0.0.1"`.
- [ ] **Step 3:** Write the failing test `App.test.tsx`: `renders main landmark with heading "Budget"`.
- [ ] **Step 4:** Run `pnpm vitest run`. Expected: FAIL. Then implement a minimal `App.tsx`.
- [ ] **Step 5:** Run `make web-check`. Expected: PASS, 100%.
- [ ] **Step 6:** Commit: `chore: scaffold web app with strict TS, 100% coverage gate and DESIGN.md`

---

### Task 16: API types, client, money and environment helpers

**Files:**
- Create: `web/src/api/types.ts`, `web/src/api/client.ts`, `web/src/lib/money.ts`, `web/src/lib/env.ts`
- Test: `web/src/api/client.test.ts`, `web/src/api/contract.test.ts`, `web/src/lib/money.test.ts`, `web/src/lib/env.test.ts`

**Interfaces:**
- Consumes: the fixtures from Task 14.
- Produces:
  - `types.ts`:
    - `Overview`, `Trends`, `MerchantRow`, `Subscription`, `ReviewItem`, `Category` (a union of the 13 strings), `Insight`. These mirror the JSON in Task 14 exactly.
    - runtime guards: `isOverview`, `isTrends`, `isMerchantRows`, `isSubscriptions`, `isReviewItems`
  - `client.ts`:
    - `getMonths(): Promise<string[]>`
    - `getOverview(month: string): Promise<Overview | null>`, where `null` means a 404
    - `getTrends()`, `getMerchants(month, category?)`, `getSubscriptions()`, `getReview()`
    - `postReview(merchant, category): Promise<{updated:number}>`
    - All of them use relative `/api/...` URLs. Non-2xx responses (other than the overview 404) throw `ApiError(status)`, whose message is `"request failed (<status>)"` and contains no response body.
  - `fmtCents(cents: number): string`: same output as Python's `fmt_cents`
  - `hasWebGL(): boolean`, `prefersReducedMotion(): boolean`

- [ ] **Step 1: Write the failing tests.**
  - `money.test.ts`:
    - the same table as Python's `test_fmt_cents_table`
    - fast-check: for integers in ±1e9, `fmtCents` matches `^-?\$\d{1,3}(,\d{3})*\.\d{2}$`
  - `contract.test.ts`:
    - for every fixture, its guard returns true
    - removing any key from a fixture makes its guard return false (generated per key)
  - `client.test.ts` (msw):
    - each function hits the right path and query
    - `getOverview` returns `null` on a 404
    - a 500 throws `ApiError` without the body
    - `postReview` sends JSON with `Content-Type: application/json`
  - `env.test.ts`: `hasWebGL` false when `getContext` returns null, true when it returns a stub; `prefersReducedMotion` follows a `matchMedia` mock.
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make web-check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat(web): add typed API client, contract guards and money formatting`

---

### Task 17: 3D scene layout math

**Files:**
- Create: `web/src/scene/layout.ts`, `web/src/scene/palette.ts`
- Test: `web/src/scene/layout.test.ts`, `web/src/scene/palette.test.ts`

**Interfaces:**
- Consumes: `Overview["by_category"]`, `Subscription[]`, `fmtCents`, the tokens in `DESIGN.md`.
- Produces:
  - `type TowerSpec = { category: Category; x: number; z: number; height: number; colour: string; cents: number; label: string }`
  - `layoutTowers(rows: Overview["by_category"], theme: "light" | "dark", opts?: { maxHeight?: number; spacing?: number }): TowerSpec[]`:
    - defaults are `maxHeight=10` and `spacing=1.6`
    - towers sit on a near-square grid centred on the origin, sorted by `current_cents` descending
    - `height = maxHeight * cents / maxCents`, with a floor of `0.05` for non-zero values
    - zero spend → height `0`
  - `layoutRings(subs: Subscription[], towers: TowerSpec[]): { merchant: string; radius: number; y: number }[]`: one ring per subscription. Rings are spread on a circle outside the grid, with radius = grid half-diagonal + 1.5 + i·0.4.
  - `interpolateTowers(from: TowerSpec[], to: TowerSpec[], t: number): TowerSpec[]`: matches towers by category; one missing on either side animates from or to height 0.
  - `cameraFor(towers: TowerSpec[]): { position: [number,number,number]; target: [number,number,number] }`: frames the whole grid at the angle in `DESIGN.md`.
  - `palette: Record<Category, { light: string; dark: string }>`, from `DESIGN.md`.

- [ ] **Step 1: Write the failing tests** (the bulk of them are fast-check):
  - `layoutTowers`:
    - empty input → `[]`
    - one category → at the origin with height `maxHeight`
    - the tallest tower equals `maxHeight`
    - all heights are within `[0, maxHeight]`
    - a non-zero spend has height ≥ 0.05
    - no two towers share an `(x, z)`
    - the grid's centroid is (0, 0) within 1e-9
    - order is by cents descending
    - `label === fmtCents(cents)`
  - `interpolateTowers`: `t=0` equals `from`, `t=1` equals `to`; heights are monotonic in `t` for each category; a category added or removed goes to or from 0.
  - `layoutRings`: the radius is always greater than the grid half-diagonal; there's one ring per subscription.
  - `cameraFor`: every tower's bounding box is inside the view frustum. Test this with three's `Frustum` on a `PerspectiveCamera` built from the result.
  - `palette.test.ts`:
    - all 13 categories have light and dark colours
    - all colours within a theme are distinct
    - each colour's contrast ratio against its theme background (from `DESIGN.md`) is ≥ 3:1
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 3:** Run `make web-check`. Expected: PASS, 100%.
- [ ] **Step 4:** Commit: `feat(web): add tested 3D layout, interpolation and palette`

---

### Task 18: 3D spending city

**Files:**
- Create: `web/src/scene/SpendingCity.tsx`, `web/src/scene/Tower.tsx`, `web/src/scene/RecurringRing.tsx`, `web/src/components/MonthScrubber.tsx`, `web/src/components/DataTable.tsx`
- Modify: `web/src/App.tsx`
- Test: `web/src/scene/SpendingCity.test.tsx`, `web/src/scene/Tower.test.tsx`, `web/src/components/MonthScrubber.test.tsx`, `web/src/components/DataTable.test.tsx`, `web/src/App.test.tsx`

**Interfaces:**
- Consumes: `layoutTowers`, `interpolateTowers`, `layoutRings`, `cameraFor`, `palette` (T17); `getMonths`, `getOverview`, `getSubscriptions`, `hasWebGL`, `prefersReducedMotion` (T16).
- Produces:
  - `<SpendingCity towers rings reducedMotion onSelect={(c: Category) => void} onHover={(c: Category | null) => void} />`
  - `<Tower spec selected hovered />`
  - `<MonthScrubber months value onChange />`:
    - a `role="slider"` with `aria-valuetext` set to the month
    - the arrow keys and Home/End change the month
    - it's animated with `motion`
  - `<DataTable rows caption />`: a real `<table>` of category / amount / vs average. It's always rendered, and visually hidden when the 3D scene is shown.
  - `App` state: `month`, `selectedCategory`. It renders `SpendingCity` only when `hasWebGL()`.
- Skills to load before coding: `emil-design-eng`, `ecc:motion-foundations`, `choreograph` (month transition choreography), `ecc:frontend-a11y`.

- [ ] **Step 1: Write the failing tests.**
  - `Tower.test.tsx` (`@react-three/test-renderer`):
    - mesh scale-y equals `spec.height`
    - the material colour equals `spec.colour`
    - the hovered state changes the emissive colour (value from `DESIGN.md`)
  - `SpendingCity.test.tsx`:
    - renders N towers for N specs, and one ring per subscription
    - a pointer-over on a tower calls `onHover(category)`
    - a click calls `onSelect(category)`
    - `skips tower animation under reduced motion`: after a props change, heights equal the target on the next frame
    - without reduced motion, heights reach the target within the duration from `DESIGN.md` (advance frames with the test renderer)
  - `MonthScrubber.test.tsx`: arrow and Home/End keys call `onChange` with the right month; `aria-valuetext` matches; clicking a month works.
  - `DataTable.test.tsx`: the caption, the row count and the `fmtCents` values; the table is in the accessibility tree.
  - `App.test.tsx` (msw):
    - `renders 2D fallback when WebGL unavailable`: no canvas, and the `DataTable` is visible
    - with WebGL, the canvas and the scrubber are both present
    - changing the month refetches the overview
    - an empty DB (404) shows the empty state `"No transactions yet. Run: budget import FILE"`
    - an API error shows `"Couldn't load data."` without technical details
- [ ] **Step 2:** Run them. Expected: FAIL. Then implement to `DESIGN.md`.
- [ ] **Step 3:** Run `make web-check`. Expected: PASS, 100%.
- [ ] **Step 4:** Run a manual visual check with `make web-build && budget dashboard`, then invoke `impeccable:impeccable` (critique/polish) and fix what it reports. Re-run `make web-check`.
- [ ] **Step 5:** Commit: `feat(web): add interactive 3D spending city with accessible fallback`

---

### Task 19: 2D panels, review queue and end-to-end tests

**Files:**
- Create: `web/src/components/Overview.tsx`, `Insights.tsx`, `Trends.tsx`, `Merchants.tsx`, `Subscriptions.tsx`, `ReviewQueue.tsx`, `web/e2e/app.spec.ts`, `web/e2e/seed.py` (builds a synthetic DB and starts the API for Playwright)
- Modify: `web/src/App.tsx`, `web/playwright.config.ts` (`webServer` runs `uv run python web/e2e/seed.py`)
- Test: one `*.test.tsx` per component, plus `web/e2e/app.spec.ts`

**Interfaces:**
- Consumes: the client (T16), `fmtCents`, `palette`; `selectedCategory` from `App` (T18).
- Produces:
  - `<Overview data />`: the total, plus the vs-average percentage with an up/down indicator that isn't conveyed by colour alone
  - `<Insights items />`: the insight text exactly as the API returns it
  - `<Trends data />`: a stacked bar chart (d3-scale, SVG) with an accessible `<title>` and `<desc>` and a data table toggle
  - `<Merchants rows />`: a table filtered by `selectedCategory`, opened by a click on a tower
  - `<Subscriptions rows />`
  - `<ReviewQueue items onApplied />`:
    - a category `<select>` and an "Apply" button per merchant
    - calls `postReview`
    - shows `"Updated {n} transactions"` on success
    - calls `onApplied` to refetch
- Skills to load before coding: `dataviz` (the Trends chart), `emil-design-eng` (panel transitions), `ecc:frontend-a11y`.

- [ ] **Step 1: Write the failing unit tests.** One file per component, covering:
  - exact rendered text from the fixture data
  - the empty state of each panel
  - keyboard operation of every control
  - `Trends`: one bar segment per category-month, with heights proportional to cents (a fast-check property on the scale function)
  - `ReviewQueue`: apply → `postReview` called with the merchant and category → success text shown → `onApplied` called; on an API error, the error text is shown and the item is kept
- [ ] **Step 2: Write the failing Playwright specs** against the real API and the seeded DB:
  - `loads overview for latest month`
  - `scrubbing months updates total`
  - `clicking a tower filters merchants`: use the keyboard equivalent as well
  - `review apply moves merchant out of queue`
  - `reduced-motion snapshot`: `page.emulateMedia({reducedMotion:"reduce"})` and a screenshot compare
  - `no WebGL shows 2D fallback`: launch with `--disable-webgl`
  - `no external requests`: `page.on("request")`; every URL must start with `http://127.0.0.1:8765`
  - `security headers present`
- [ ] **Step 3:** Run them. Expected: FAIL. Then implement.
- [ ] **Step 4:** Run `make web-check && make web-build && make e2e`. Expected: PASS, 100% coverage.
- [ ] **Step 5:** Invoke `impeccable:impeccable` (audit) and `ecc:accessibility`, and fix the findings. Re-run Step 4.
- [ ] **Step 6:** Commit: `feat(web): add insight panels, review queue and e2e suite`

---

### Task 20: Static privacy rules, mutation gate, final verification

**Files:**
- Create: `tests/test_static_rules.py`
- Modify: `Makefile` (the `mutate` target and its threshold check; `verify: check thorough web-check web-build e2e mutate`)

**Interfaces:**
- Consumes: the whole tree.

- [ ] **Step 1:** Write the failing tests:
  - `test_no_network_imports_in_src`:
    - parse every `src/**/*.py` with `ast`
    - no import of `socket`, `urllib`, `http`, `requests`, `httpx` or `aiohttp`
    - `fastapi`/`uvicorn`/`starlette` are allowed only under `src/budget/api/`
    - `webbrowser` is allowed only in `cli.py`
  - `test_no_print_of_raw_description`: use `ast`; `print`/`logging` calls in `src/` never reference a variable named `description` or `data`, except in `cli.py`'s print of `RowChange.cleaned`
  - `test_gitignore_entries`: the exact entries from Global Constraints and Task 0
  - `test_example_config_has_placeholder_name_only`
  - `test_web_dist_has_no_remote_urls`: skipped with a clear reason if `web/dist` doesn't exist; otherwise no `http://` or `https://` URL in any built file except `http://127.0.0.1`, `http://localhost`, and the `www.w3.org` namespace strings
  - `test_web_package_has_no_analytics_deps`: `package.json` dependencies contain none of `@sentry/*`, `posthog*`, `@vercel/analytics`, `mixpanel*` or `@google-analytics/*`
- [ ] **Step 2:** Run them. They should FAIL on any violation, then PASS once the earlier tasks have been followed. If a test passes immediately, temporarily add `import socket` to a src file and confirm the test fails, then remove the import.
- [ ] **Step 3:** Run `uv run mutmut run`, then `uv run mutmut results`.
  - Gate: 0 surviving mutants in `src/budget/privacy/`, and ≥ 90% killed overall.
  - For each surviving mutant, add a test that kills it. Don't change the threshold.
  - Run Stryker (`@stryker-mutator/vitest-runner`) on `web/src/scene/layout.ts` and `web/src/lib/money.ts`, with a gate of ≥ 90%.
- [ ] **Step 4:** Run `make verify`. Expected: everything PASSES, with 100% coverage in both Python and web.
- [ ] **Step 5: Manual acceptance (user).**
  1. Copy `budget.example.toml` to `budget.toml` and set your real name in `owner_names`.
  2. Run `budget import` on one real Amex and one real Rogers export.
  3. Read every `row N: … [removed: …]` line and confirm nothing personal is left.
  4. Run `budget review`, then `budget summary`, then `make web-build && budget dashboard`.
  5. Explore the 3D city: scrub the months, click the towers, then turn on reduced motion in your OS settings and reload.
  6. Run `sqlite3 data/budget.db .dump | grep -i "<your surname>"`. Expected: no output.
- [ ] **Step 6:** Commit: `test: add static privacy rules and mutation gate`

---

## Test volume (estimated)

| Area | Explicit cases | Property tests |
|---|---|---|
| money, models | ~50 | 1 |
| guard | ~120 | 2 |
| scrub | ~170 | 5 |
| parsers + detect | ~40 | 4 |
| categorize | ~160 | 2 |
| ids + store | ~25 | 1 |
| pipeline + e2e privacy | ~20 | 1 |
| analytics + insights | ~40 | 3 |
| cli | ~20 | — |
| API + security + contract | ~45 | — |
| web: client, contract, money, env | ~60 | 2 (fast-check) |
| web: 3D layout + palette | ~25 | 8 (fast-check) |
| web: scene + components | ~70 | 1 |
| Playwright e2e | 8 | — |
| static rules | ~8 | — |
| **Total** | **~860** | **30 properties ≈ 6,000 (dev) / 100,000+ (thorough) generated cases** |

Mutation testing in Task 20 is the check that these tests catch real bugs, not just run the code.
