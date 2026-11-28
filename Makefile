.PHONY: fmt check test

fmt:
	uv run ruff format .

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run basedpyright
	uv run pytest

test:
	uv run pytest
