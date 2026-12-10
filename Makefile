PYTHON ?= .venv/bin/python

.PHONY: list fetch build validate price test

list:
	$(PYTHON) -m mag7 list

fetch:
	$(PYTHON) -m mag7 fetch NVDA --refresh

build:
	$(PYTHON) -m mag7 build NVDA

validate:
	$(PYTHON) -m mag7 validate NVDA

price:
	$(PYTHON) -m mag7 price NVDA

test:
	$(PYTHON) -m pytest -q
