#!/bin/sh
# Assemble the ActPath API from a pinned public GitHub commit plus a small overlay.
set -eu
SHA="${ACTPATH_SHA:-71bbc24057a1f55bd6f54245040047d5f46e25ff}"
echo "Fetching maxprojects08-sys/actpath@$SHA"
curl -sSL "https://codeload.github.com/maxprojects08-sys/actpath/tar.gz/$SHA" -o /tmp/actpath.tgz
tar -xzf /tmp/actpath.tgz --strip-components=1 --exclude='*/tests' --exclude='*/web' --exclude='*/data/sources' --exclude='*/data/commission_benchmarks' --exclude='*/vercel.json' --exclude='*/pyproject.toml' --exclude='*/build.sh'
if [ -f overlay/changes.diff ]; then
  (git apply --whitespace=nowarn overlay/changes.diff || patch -p1 < overlay/changes.diff)
  echo "Applied overlay/changes.diff"
fi
mkdir -p public && printf "ActPath API. See /api/health\n" > public/index.txt
ls -la data api
