#!/bin/sh
# Rebuild only the changed compiler unit from the exact audit baseline.
set -eu
tree=$(realpath "$1")
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp)
cp "$tree/src/perpet.c" "$tmp"
trap 'cp "$tmp" "$tree/src/perpet.c"; rm -f "$tmp"' EXIT
git -C "$root" show a567c0286004919f4a2cc1d969e15ff513737bdb:src/perpet.c > "$tree/src/perpet.c"
(cd "$tree" && make -j2 ick)
cp "$tree/ick" "$tree/ick-audit-before"
cp "$tmp" "$tree/src/perpet.c"
(cd "$tree" && make -j2 ick)
