PYTHON ?= python

.PHONY: setup judge verify test test-slow eval forge-test forge-deploy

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

# Forge app (Jira, Confluence, Rovo): unit and render tests plus the UI Kit type check.
forge-test:
	cd forge && npm ci --no-audit --no-fund --legacy-peer-deps && npm test && npm run check:ui

# One command: test, register on first run, deploy and install. Needs FORGE_EMAIL, FORGE_API_TOKEN; optional FORGE_SITE.
forge-deploy:
	cd forge && ./scripts/deploy.sh
