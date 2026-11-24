VENV ?= .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
STORE ?= store/citeweave

.PHONY: install data demo serve test lint verify clean

install:
	python3 -m venv $(VENV)
	$(PIP) install -U pip
	$(PIP) install -r requirements-dev.txt
	$(PIP) install -e .

data:
	$(PIP) install -r requirements-build.txt
	$(PY) scripts/build_dataset.py

demo:
	$(PY) -m citeweave ingest data/knowledge-graph.json --store $(STORE) --reset

serve:
	$(PY) -m citeweave serve --store $(STORE)

test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check citeweave tests scripts

verify:
	$(PY) -m citeweave verify --store $(STORE)

clean:
	rm -rf $(VENV) .pytest_cache .ruff_cache
	rm -rf $(STORE)
