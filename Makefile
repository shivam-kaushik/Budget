.PHONY: check test thorough mutate web-check web-build e2e verify

check:
	uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src && uv run pytest

test:
	uv run pytest

thorough:
	HYPOTHESIS_PROFILE=thorough uv run pytest

# Fresh run each time: mutmut skips re-testing mutants when only tests changed.
mutate:
	rm -rf mutants
	uv run mutmut run
	uv run mutmut export-cicd-stats
	uv run mutmut results | uv run python scripts/mutation_gate.py
	cd web && pnpm mutate

web-check:
	cd web && pnpm check

web-build:
	cd web && pnpm build

e2e:
	cd web && pnpm e2e

verify: check thorough web-check web-build e2e mutate
