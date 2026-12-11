PYTHON ?= python

.PHONY: setup judge verify test test-slow eval

# One command: venv, requirements, store SHA-256 check, web build, then API + web app (see README "One command").
setup:
	./setup.sh

# Read-only judge smoke: store hash, layer counts and three timed headline Cypher queries (< 30 s).
judge:
	$(PYTHON) scripts/judge_smoke.py

verify:
	$(PYTHON) -m actpath.verify

test:
	$(PYTHON) -m pytest -q

test-slow:
	$(PYTHON) -m pytest -q -m slow

eval:
	$(PYTHON) -m scripts.run_eval
