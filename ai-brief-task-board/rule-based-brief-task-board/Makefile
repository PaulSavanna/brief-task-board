PYTHON ?= python

install:
	$(PYTHON) -m pip install -e .[dev]

test:
	pytest

lint:
	ruff check .

frontend-check:
	for file in frontend/*.js; do node --check $$file; done

typecheck:
	mypy backend config

check: lint frontend-check typecheck test

run:
	uvicorn app:app --host 127.0.0.1 --port 8002 --reload
