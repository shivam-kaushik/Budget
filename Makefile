.PHONY: check test thorough mutate web-check web-build e2e

check:
	uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src && uv run pytest

test:
	uv run pytest

thorough:
	HYPOTHESIS_PROFILE=thorough uv run pytest

mutate:
	uv run mutmut run

web-check:
	cd web && pnpm check

web-build:
	cd web && pnpm build

e2e:
	cd web && pnpm e2e
