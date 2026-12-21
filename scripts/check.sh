#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

node --check luci-app-dufs/htdocs/luci-static/resources/view/dufs.js
node scripts/test-view.mjs
python3 -m py_compile scripts/lmo.py scripts/build-root.py scripts/pack.py scripts/check.py
python3 scripts/check.py
sh -n dufs/files/dufs.init
echo "check.sh: OK"

