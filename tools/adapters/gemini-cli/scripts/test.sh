#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# ruff + pytest in Docker as the calling user. Step 1 fetches pinned wheels into out/deps
# (network, once); step 2 runs offline against them.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
image="${IMAGE:-python:3.12-slim}"
mkdir -p "$here/out/home" "$here/out/deps"
run() { docker run --rm --user "$(id -u):$(id -g)" -e HOME=/w/out/home -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$here":/w:ro -v "$here/out":/w/out -w /w "$@"; }
[ -f "$here/out/deps/.ok" ] || run "$image" sh -c 'pip install -q --disable-pip-version-check \
  --no-warn-script-location --only-binary=:all: --target out/deps pytest==8.3.4 ruff==0.8.6 \
  && touch out/deps/.ok'
run --network none -e PYTHONPATH=/w/out/deps "$image" sh -c \
  'out/deps/bin/ruff format --no-cache --check src tests && out/deps/bin/ruff check --no-cache src tests \
   && python -m pytest -q -p no:cacheprovider'
