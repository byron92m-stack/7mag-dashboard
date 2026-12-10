PYTHON ?= .venv/bin/python

.PHONY: list fetch-nvda fetch-aapl fetch build validate price test

list:
	$(PYTHON) -m mag7 list

fetch-nvda:
	$(PYTHON) -m mag7 fetch NVDA --refresh

fetch-aapl:
	$(PYTHON) -m mag7 fetch AAPL --refresh

fetch:
	$(PYTHON) -m mag7 fetch NVDA
	$(PYTHON) -m mag7 fetch AAPL

build:
	$(PYTHON) -m mag7 build NVDA
	$(PYTHON) -m mag7 build AAPL

validate:
	$(PYTHON) -m mag7 validate NVDA
	$(PYTHON) -m mag7 validate AAPL

price:
	$(PYTHON) -m mag7 price NVDA
	$(PYTHON) -m mag7 price AAPL

test:
	$(PYTHON) -m pytest -q
