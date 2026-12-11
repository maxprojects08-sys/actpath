#!/usr/bin/env bash
# One command: check Python and Node, create .venv, install the API, verify the Relate store,
# build the web app against the local API, then run both until Ctrl-C.
#
#   ./setup.sh                      # API on 127.0.0.1:8100, web app on 127.0.0.1:8101
#   API_PORT=8120 WEB_PORT=8121 ./setup.sh
#   ./setup.sh --no-start           # install and verify only
#
# Safe to run again: each step is skipped when its inputs have not changed.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
ROOT="$(pwd)"

API_PORT="${API_PORT:-8100}"
WEB_PORT="${WEB_PORT:-8101}"
HOST="${HOST:-127.0.0.1}"
START=true
for arg in "$@"; do
  case "$arg" in
    --no-start) START=false ;;
    -h|--help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "setup.sh: unknown argument '$arg' (try --help)" >&2; exit 2 ;;
  esac
done

step() { printf '\n==> %s\n' "$*"; }
fail() { printf 'setup.sh: %s\n' "$*" >&2; exit 1; }
sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}
sha256_text() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum | cut -d' ' -f1
  else shasum -a 256 | cut -d' ' -f1; fi
}
port_free() {
  "$VENV_PYTHON" - "$HOST" "$1" <<'PY'
import socket, sys
s = socket.socket()
try:
    s.bind((sys.argv[1], int(sys.argv[2])))
except OSError:
    raise SystemExit(1)
finally:
    s.close()
PY
}

# 1. Python 3.12 (3.11+ accepted) and Node 20+ ------------------------------------------------
step "Checking Python and Node"
if [[ -z "${PYTHON_BIN:-}" ]]; then
  for candidate in python3.12 python3.13 python3.11 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && \
       "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"; break
    fi
  done
fi
[[ -n "${PYTHON_BIN:-}" ]] && command -v "$PYTHON_BIN" >/dev/null 2>&1 || \
  fail "Python 3.12 not found. Install it (Ubuntu: sudo apt install python3.12 python3.12-venv; macOS: brew install python@3.12) or set PYTHON_BIN."
"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' || \
  fail "$PYTHON_BIN is older than Python 3.11. Install Python 3.12 or set PYTHON_BIN."
PY_VERSION="$("$PYTHON_BIN" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
echo "Python $PY_VERSION ($(command -v "$PYTHON_BIN"))"
[[ "$PY_VERSION" == "3.12" ]] || echo "note: setup.sh is tested with Python 3.12; continuing with $PY_VERSION."

command -v node >/dev/null 2>&1 || fail "Node.js 20+ not found. Install it from https://nodejs.org/."
command -v npm >/dev/null 2>&1 || fail "npm not found. It ships with Node.js 20+."
NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]')"
(( NODE_MAJOR >= 20 )) || fail "Node $(node --version) is too old; web/package.json needs Node 20 or newer."
echo "Node $(node --version), npm $(npm --version)"

# 2. Virtual environment ------------------------------------------------------------------------
step "Python virtual environment (.venv)"
VENV_PYTHON="$ROOT/.venv/bin/python"
if [[ -x "$VENV_PYTHON" ]] && [[ "$("$VENV_PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)" != "$PY_VERSION" ]]; then
  echo "Existing .venv uses another Python version; recreating it."
  rm -rf .venv
fi
if [[ ! -x "$VENV_PYTHON" ]]; then
  "$PYTHON_BIN" -m venv .venv || fail "could not create .venv (Ubuntu: sudo apt install python${PY_VERSION}-venv)."
  echo "Created .venv"
else
  echo "Reusing .venv"
fi

# 3. Requirements -------------------------------------------------------------------------------
step "Installing requirements.txt and requirements-api.txt"
REQ_STAMP=".venv/.actpath-requirements"
REQ_HASH="$(cat requirements.txt requirements-api.txt | sha256_text)"
if [[ -f "$REQ_STAMP" && "$(cat "$REQ_STAMP")" == "$REQ_HASH" ]] && \
   "$VENV_PYTHON" -c 'import relate, fastapi, uvicorn' >/dev/null 2>&1; then
  echo "Requirements unchanged; skipping pip."
else
  "$VENV_PYTHON" -m pip install --disable-pip-version-check -q -r requirements.txt -r requirements-api.txt
  echo "$REQ_HASH" > "$REQ_STAMP"
fi
"$VENV_PYTHON" -c 'from importlib.metadata import version; print("relate-db", version("relate-db"))'

# 4. Verify the Relate store --------------------------------------------------------------------
step "Verifying data/ai_act.rl"
[[ -f data/ai_act.rl && -f data/ai_act.rl.sha256 ]] || fail "data/ai_act.rl or data/ai_act.rl.sha256 is missing."
EXPECTED_SHA256="$(cut -d' ' -f1 data/ai_act.rl.sha256)"
ACTUAL_SHA256="$(sha256_of data/ai_act.rl)"
echo "expected $EXPECTED_SHA256 (data/ai_act.rl.sha256)"
echo "actual   $ACTUAL_SHA256"
[[ "$ACTUAL_SHA256" == "$EXPECTED_SHA256" ]] || \
  fail "SHA-256 mismatch: data/ai_act.rl is not the published store. Restore it with: git checkout -- data/ai_act.rl"
export ACTPATH_EXPECTED_STORE_SHA256="$EXPECTED_SHA256"
# The judge smoke opens the store read-only, checks the integrity seal (and the pin above) and
# runs three timed Cypher queries; it exits non-zero if anything is off.
if ! JUDGE_OUTPUT="$("$VENV_PYTHON" -m actpath.judge 2>&1)"; then
  printf '%s\n' "$JUDGE_OUTPUT"
  fail "python -m actpath.judge failed; see the output above."
fi
printf '%s\n' "$JUDGE_OUTPUT" | sed -n '1,9p'
echo "(full report: make judge, or python -m actpath.judge)"

# 5. Web dependencies ---------------------------------------------------------------------------
step "Installing web dependencies (npm ci in web/)"
LOCK_STAMP="web/node_modules/.actpath-package-lock"
LOCK_HASH="$(sha256_of web/package-lock.json)"
if [[ -f "$LOCK_STAMP" && "$(cat "$LOCK_STAMP")" == "$LOCK_HASH" ]]; then
  echo "package-lock.json unchanged; skipping npm ci."
else
  (cd web && npm ci --no-audit --no-fund)
  echo "$LOCK_HASH" > "$LOCK_STAMP"
fi

# 6. Build the web app against the local API ----------------------------------------------------
# web/next.config.mjs proxies /api/* to ACTPATH_API_ORIGIN; `next build` bakes that rewrite in,
# so the build is redone whenever the API origin or the web/ sources change.
API_ORIGIN="http://$HOST:$API_PORT"
step "Building the web app (ACTPATH_API_ORIGIN=$API_ORIGIN)"
BUILD_STAMP="web/.next/actpath-build"
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  WEB_STATE="$(git rev-parse HEAD:web 2>/dev/null || true)
$(git diff HEAD -- web 2>/dev/null | sha256_text)
$(git ls-files -o --exclude-standard -- web 2>/dev/null | sha256_text)"
else
  WEB_STATE="no-git-$(date +%s)"
fi
BUILD_KEY="$(printf '%s\n%s\n' "$API_ORIGIN" "$WEB_STATE" | sha256_text)"
if [[ -f web/.next/BUILD_ID && -f "$BUILD_STAMP" && "$(cat "$BUILD_STAMP")" == "$BUILD_KEY" ]]; then
  echo "web/ and API origin unchanged; skipping next build."
else
  (cd web && ACTPATH_API_ORIGIN="$API_ORIGIN" NEXT_TELEMETRY_DISABLED=1 npm run build)
  echo "$BUILD_KEY" > "$BUILD_STAMP"
fi

if [[ "$START" == false ]]; then
  step "Done (--no-start). Run ./setup.sh to start the API and the web app."
  exit 0
fi

# 7. Start both servers -------------------------------------------------------------------------
step "Starting the API and the web app"
port_free "$API_PORT" || fail "port $API_PORT is in use; pick another with API_PORT=..."
port_free "$WEB_PORT" || fail "port $WEB_PORT is in use; pick another with WEB_PORT=..."

PIDS=()
cleanup() {
  trap - INT TERM EXIT
  if ((${#PIDS[@]})); then
    printf '\nStopping the API and the web app...\n'
    for pid in "${PIDS[@]}"; do
      pkill -TERM -P "$pid" 2>/dev/null || true
      kill -TERM "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
  fi
}
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM
trap cleanup EXIT

"$VENV_PYTHON" -m uvicorn api.index:app --host "$HOST" --port "$API_PORT" &
PIDS+=("$!")
(cd web && NEXT_TELEMETRY_DISABLED=1 exec ./node_modules/.bin/next start -H "$HOST" -p "$WEB_PORT") &
PIDS+=("$!")

for _ in $(seq 1 60); do
  if "$VENV_PYTHON" - "$API_ORIGIN/api/health" "http://$HOST:$WEB_PORT/" <<'PY' >/dev/null 2>&1
import sys, urllib.request
for url in sys.argv[1:]:
    urllib.request.urlopen(url, timeout=2).read()
PY
  then READY=true; break; fi
  for pid in "${PIDS[@]}"; do kill -0 "$pid" 2>/dev/null || fail "a server exited during startup; see the log above."; done
  sleep 1
done
[[ "${READY:-false}" == true ]] || fail "the servers did not answer within 60 seconds."

cat <<EOF

ActPath is running (Ctrl-C stops both servers).
  API          $API_ORIGIN/api/health
  Web app      http://$HOST:$WEB_PORT/
  Judge mode   http://$HOST:$WEB_PORT/?mode=judge
EOF

# Run until Ctrl-C, or until either server stops; the EXIT trap then stops the other one.
# (A polling loop rather than `wait -n`, which the bash 3.2 shipped with macOS lacks.)
while :; do
  for pid in "${PIDS[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "A server stopped; shutting down the other one."
      exit 1
    fi
  done
  sleep 1
done
