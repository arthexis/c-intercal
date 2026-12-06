#!/bin/sh
# Build the requested historical compiler with the same generated support files.
set -eu
tree=$(realpath "$1")
base=${2:-a567c0286004919f4a2cc1d969e15ff513737bdb}
output=${3:-ick-audit-before}
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
for f in perpet.c feh2.c; do cp "$tree/src/$f" "$tmp/$f"; done
restore() { for f in perpet.c feh2.c; do cp "$tmp/$f" "$tree/src/$f"; done; }
trap 'restore; rm -rf "$tmp"' EXIT
for f in perpet.c feh2.c; do git -C "$root" show "$base:src/$f" > "$tree/src/$f"; done
(cd "$tree" && make -j2 ick)
cp "$tree/ick" "$tree/$output"
restore
(cd "$tree" && make -j2 ick)
