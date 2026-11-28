.PHONY: fmt check test ingest update

fmt:
	uv run ruff format .

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run basedpyright
	uv run pytest

test:
	uv run pytest

ingest:
	uv run python -m tunihack_ti.ingest

update:
	uv run python -m tunihack_ti.ingest --update
