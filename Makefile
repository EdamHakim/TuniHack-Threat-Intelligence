.PHONY: fmt check test ingest update evidence evidence-validate replay model select llm-proxy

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

# final run: scores the test window, which happens once, with the chosen model (AGENTS.md).
# Done on 29 Nov 2026: it now refuses while eval/evidence-test.json exists; use evidence-validate
evidence: replay
	uv run python -m tunihack_ti.evaluate --window validate --window test

# Time Machine events over the test window (~20 min); part of the final run
replay:
	uv run python -m tunihack_ti.evaluate.replay

# while choosing the model: validation window only
evidence-validate:
	uv run python -m tunihack_ti.evaluate --window validate

model:
	uv run python -m tunihack_ti.model

select:
	uv run python -m tunihack_ti.model select

# PYTHONUTF8: the proxy prints a unicode banner, which crashes on a Windows cp1252 console
llm-proxy: export PYTHONUTF8 = 1
llm-proxy:
	uv run --group proxy litellm --config config/litellm.yaml --host 127.0.0.1 --port 4000
