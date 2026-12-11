PYTHON ?= python

.PHONY: judge verify test test-slow eval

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
