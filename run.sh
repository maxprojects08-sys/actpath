#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
RUN_MODE="${1:-streamlit}"
if [[ "$RUN_MODE" != "streamlit" && "$RUN_MODE" != "--api" ]]; then
  echo "Usage: ./run.sh [--api]" >&2
  exit 2
fi
API_MODE=false
if [[ "$RUN_MODE" == "--api" ]]; then API_MODE=true; fi
if [[ -z "${PYTHON_BIN:-}" ]]; then
  for candidate in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && \
      "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  done
fi

if [[ -z "${PYTHON_BIN:-}" ]] || ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "ActPath needs Python 3.11 or newer. macOS: brew install python@3.13. Ubuntu: sudo apt install python3.12 python3.12-venv. Or set PYTHON_BIN." >&2
  exit 1
fi
if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
  echo "ActPath needs Python 3.11 or newer. macOS: brew install python@3.13. Ubuntu: sudo apt install python3.12 python3.12-venv. Or set PYTHON_BIN." >&2
  exit 1
fi
TARGET_PYTHON_VERSION=$("$PYTHON_BIN" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')

VENV_PYTHON=".venv/bin/python"
if [[ -e .venv ]] && { [[ ! -x "$VENV_PYTHON" ]] || ! "$VENV_PYTHON" -c \
  'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; }; then
  rm -rf .venv
fi
if [[ -x "$VENV_PYTHON" ]] && [[ "$("$VENV_PYTHON" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')" != "$TARGET_PYTHON_VERSION" ]]; then
  rm -rf .venv
fi
if [[ -x "$VENV_PYTHON" ]] && ! "$VENV_PYTHON" -c 'import streamlit, relate' >/dev/null 2>&1; then
  rm -rf .venv
fi
if [[ ! -x "$VENV_PYTHON" ]]; then
  "$PYTHON_BIN" -m venv .venv
fi

if ! "$VENV_PYTHON" -c 'import streamlit, relate' >/dev/null 2>&1; then
  "$VENV_PYTHON" -m pip install -r requirements.txt
fi

if [[ "$API_MODE" == true ]] && ! "$VENV_PYTHON" -c 'import fastapi, uvicorn' >/dev/null 2>&1; then
  "$VENV_PYTHON" -m pip install -r requirements-api.txt
fi

if [[ "$API_MODE" == true ]]; then
  exec "$VENV_PYTHON" -m uvicorn api.index:app --reload --port 8000
fi
exec "$VENV_PYTHON" -m streamlit run app.py
