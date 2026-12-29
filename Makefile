.PHONY: install run bot test compile clean

PY ?= .venv/bin/python

install:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

run: bot

bot:
	./start.sh

test:
	$(PY) tests/test_utils.py
	$(PY) tests/test_project.py

compile:
	$(PY) -m py_compile main.py utils.py emoji.py ai_service.py storage.py cog/*.py

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +