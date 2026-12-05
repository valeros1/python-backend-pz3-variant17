PYTHON = .venv/bin/python

.PHONY: install examples run worker worker-once test lint

install:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements.txt

examples:
	$(PYTHON) -m examples.demo

run:
	$(PYTHON) -m uvicorn src.server:app --host 127.0.0.1 --port 8000

worker:
	$(PYTHON) -m src.worker

worker-once:
	$(PYTHON) -m src.worker --once

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m pycodestyle src examples tests --max-line-length=80
