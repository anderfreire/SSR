.PHONY: lint typecheck test check silver

lint:
	.venv/bin/ruff check src tests
	.venv/bin/ruff format --check src tests

typecheck:
	.venv/bin/mypy src

test:
	.venv/bin/pytest -v

check: lint typecheck test

silver:
	.venv/bin/python -m ssr_ec.etl.silver
