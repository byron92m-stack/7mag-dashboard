PYTHON ?= .venv/bin/python

.PHONY: list fetch-nvda fetch-aapl fetch-msft fetch-googl fetch-amzn fetch-meta fetch-tsla fetch build compare validate price market test test-full hashes check update

list:
	$(PYTHON) -m mag7 list

fetch-nvda:
	$(PYTHON) -m mag7 fetch NVDA --refresh

fetch-aapl:
	$(PYTHON) -m mag7 fetch AAPL --refresh

fetch-msft:
	$(PYTHON) -m mag7 fetch MSFT --refresh

fetch-googl:
	$(PYTHON) -m mag7 fetch GOOGL --refresh

fetch-amzn:
	$(PYTHON) -m mag7 fetch AMZN --refresh

fetch-meta:
	$(PYTHON) -m mag7 fetch META --refresh

fetch-tsla:
	$(PYTHON) -m mag7 fetch TSLA --refresh

fetch:
	$(PYTHON) -m mag7 fetch NVDA
	$(PYTHON) -m mag7 fetch AAPL
	$(PYTHON) -m mag7 fetch MSFT
	$(PYTHON) -m mag7 fetch GOOGL
	$(PYTHON) -m mag7 fetch AMZN
	$(PYTHON) -m mag7 fetch META
	$(PYTHON) -m mag7 fetch TSLA

build:
	$(PYTHON) -m mag7 build NVDA
	$(PYTHON) -m mag7 build AAPL
	$(PYTHON) -m mag7 build MSFT
	$(PYTHON) -m mag7 build GOOGL
	$(PYTHON) -m mag7 build AMZN
	$(PYTHON) -m mag7 build META
	$(PYTHON) -m mag7 build TSLA
	$(PYTHON) -m mag7 compare

compare:
	$(PYTHON) -m mag7 compare

validate:
	$(PYTHON) -m mag7 validate NVDA
	$(PYTHON) -m mag7 validate AAPL
	$(PYTHON) -m mag7 validate MSFT
	$(PYTHON) -m mag7 validate GOOGL
	$(PYTHON) -m mag7 validate AMZN
	$(PYTHON) -m mag7 validate META
	$(PYTHON) -m mag7 validate TSLA

price:
	$(PYTHON) -m mag7 price NVDA
	$(PYTHON) -m mag7 price AAPL
	$(PYTHON) -m mag7 price MSFT
	$(PYTHON) -m mag7 price GOOGL
	$(PYTHON) -m mag7 price AMZN
	$(PYTHON) -m mag7 price META
	$(PYTHON) -m mag7 price TSLA

market:
	$(PYTHON) -m mag7 market NVDA
	$(PYTHON) -m mag7 market AAPL
	$(PYTHON) -m mag7 market MSFT
	$(PYTHON) -m mag7 market GOOGL
	$(PYTHON) -m mag7 market AMZN
	$(PYTHON) -m mag7 market META
	$(PYTHON) -m mag7 market TSLA

test:
	$(PYTHON) -m pytest -q -m "not raw"

test-full:
	$(PYTHON) -m pytest -q

hashes:
	$(PYTHON) tools/update_golden_hashes.py

check: test build
	$(PYTHON) tools/update_golden_hashes.py --check

update:
	@test -n "$(TICKER)" || (echo "Usage: make update TICKER=AAPL"; exit 1)
	$(PYTHON) -m mag7 fetch $(TICKER) --refresh
	$(PYTHON) -m mag7 market $(TICKER)
	$(PYTHON) -m mag7 validate $(TICKER)
	$(MAKE) build
	$(PYTHON) tools/update_golden_hashes.py
	$(PYTHON) -m pytest -q
