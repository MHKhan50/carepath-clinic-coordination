.PHONY: install test lint format

install:
	python -m pip install "pytest"

test:
	python -m pytest -q

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .
