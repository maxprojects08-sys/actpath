#!/usr/bin/env bash
# One-command deploy of the ActPath Forge app: checks, tests, registers the app on first run, deploys, and installs
# (or upgrades) it on a site for Jira and Confluence.
#
#   FORGE_EMAIL=... FORGE_API_TOKEN=... FORGE_SITE=your-site.atlassian.net ./scripts/deploy.sh
#
# Optional: FORGE_ENV (default development), FORGE_PRODUCTS (default "Jira Confluence"), SKIP_TESTS=1,
# FORGE_DEVELOPER_SPACE_ID (Developer Space to register the app in on the first deploy).
# Credentials are read from the environment by the Forge CLI. This script never prints them.
set -euo pipefail
cd "$(dirname "$0")/.."

ENVIRONMENT="${FORGE_ENV:-development}"
PRODUCTS="${FORGE_PRODUCTS:-Jira Confluence}"
step() { printf '\n==> %s\n' "$1"; }

step "Checking credentials"
if [[ -z "${FORGE_EMAIL:-}" || -z "${FORGE_API_TOKEN:-}" ]]; then
  echo "Set FORGE_EMAIL and FORGE_API_TOKEN (an Atlassian API token without scopes) in the environment first." >&2
  exit 1
fi
if ! command -v forge >/dev/null 2>&1; then
  step "Installing the Forge CLI"
  npm install -g @forge/cli@latest >/dev/null
fi
forge settings set usage-analytics false >/dev/null 2>&1 || true
if ! forge whoami >/dev/null 2>&1; then
  echo "The Forge CLI rejected these credentials (token expired or wrong email). Create a new API token at" >&2
  echo "https://id.atlassian.com/manage-profile/security/api-tokens and set FORGE_API_TOKEN again." >&2
  exit 1
fi
echo "Forge credentials accepted."

step "Installing dependencies"
npm ci --no-audit --no-fund --legacy-peer-deps >/dev/null

if [[ "${SKIP_TESTS:-0}" != "1" ]]; then
  step "Running tests and the UI type check"
  npm test --silent
  npm run --silent check:ui
fi

if grep -q 'app/00000000-0000-0000-0000-000000000000' manifest.yml; then
  step "Registering the app (first deploy only; commit the new app id in manifest.yml afterwards)"
  SPACE_ARGS=()
  if [[ -n "${FORGE_DEVELOPER_SPACE_ID:-}" ]]; then SPACE_ARGS=(-s "${FORGE_DEVELOPER_SPACE_ID}"); fi
  forge register "ActPath EU AI Act" "${SPACE_ARGS[@]}" --accept-terms --non-interactive
fi

step "Linting the manifest"
forge lint

step "Deploying to ${ENVIRONMENT}"
forge deploy -e "${ENVIRONMENT}" --non-interactive

if [[ -n "${FORGE_SITE:-}" ]]; then
  for product in ${PRODUCTS}; do
    step "Installing on ${FORGE_SITE} (${product})"
    if ! forge install -e "${ENVIRONMENT}" --site "${FORGE_SITE}" --product "${product}" --confirm-scopes --non-interactive; then
      echo "Already installed; upgrading instead."
      forge install --upgrade -e "${ENVIRONMENT}" --site "${FORGE_SITE}" --product "${product}" --confirm-scopes --non-interactive
    fi
  done
else
  echo
  echo "Deployed. Set FORGE_SITE=your-site.atlassian.net to install it on a site in the same command."
fi
