.PHONY: check test thorough mutate

check:
	uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src && uv run pytest

test:
	uv run pytest

thorough:
	HYPOTHESIS_PROFILE=thorough uv run pytest

mutate:
	uv run mutmut run
