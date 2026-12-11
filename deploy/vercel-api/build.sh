#!/bin/sh
# Assemble the ActPath API from a pinned public GitHub commit (the repository is public, so no token is needed).
# Set ACTPATH_SHA, or edit the default below, to ship a new commit. Optional overlay/*.diff patches still apply on top.
set -eu
SHA="${ACTPATH_SHA:-8b50f68546f10138c0eeb6edae3157f67e67f345}"
echo "Fetching maxprojects08-sys/actpath@$SHA"
curl -fsSL "https://codeload.github.com/maxprojects08-sys/actpath/tar.gz/$SHA" -o /tmp/actpath.tgz
tar -xzf /tmp/actpath.tgz --strip-components=1 --exclude='*/tests' --exclude='*/web' --exclude='*/data/sources' --exclude='*/data/commission_benchmarks' --exclude='*/vercel.json' --exclude='*/pyproject.toml' --exclude='*/build.sh'
for p in overlay/*.diff; do
  [ -f "$p" ] || continue
  git apply --recount --whitespace=nowarn "$p"
  echo "Applied $p"
done
mkdir -p public && printf "ActPath API. See /api/health\n" > public/index.txt
ls -la data api
