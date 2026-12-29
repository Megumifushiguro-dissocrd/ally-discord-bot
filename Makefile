.PHONY: install run bot web all test compile clean

PY ?= .venv/bin/python

install:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

run: all

bot:
	./start.sh bot

web:
	./start.sh web

all:
	./start.sh all

test:
	$(PY) tests/test_utils.py
	$(PY) tests/test_project.py

compile:
	$(PY) -m py_compile main.py web.py utils.py emoji.py cog/*.py

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
