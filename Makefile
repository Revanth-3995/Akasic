.PHONY: setup demo test bench verify clean

PYTHON := $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,$(if $(wildcard .venv/bin/python),.venv/bin/python,python3))

setup:
	$(PYTHON) run.py setup

demo:
	$(PYTHON) run.py demo

test:
	$(PYTHON) run.py test

bench:
	$(PYTHON) run.py bench --quick

bench-full:
	$(PYTHON) run.py bench --full

verify:
	$(PYTHON) run.py verify

clean:
	rm -rf data/ build/ dist/ *.egg-info .pytest_cache .coverage htmlcov .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +

