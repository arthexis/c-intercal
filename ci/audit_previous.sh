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
# The historical optimizer is being compared on the current build's
# skeleton and callback ABI. Apply only the three typed setter sites from
# upstream commit 6bfb12a; keep all earlier optimizer output and placement
# unchanged so the source and preprocessor equivalence checks remain strict.
python3 - "$tree/src/feh2.c" <<'PYCODE'
from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
edits=(
    (',os%dspot%lu);', ',(void (*)(void))os%dspot%lu);', 2),
    ('    f(a,0);', '    ((void (*)(ick_type32, void (*)(void)))f)(a,0);', 1),
)
for old,new,count in edits:
    if s.count(old)!=count:
        raise SystemExit("historical callback adapter no longer matches exactly")
    s=s.replace(old,new)
p.write_text(s)
PYCODE
(cd "$tree" && make -j2 ick)
cp "$tree/ick" "$tree/$output"
restore
(cd "$tree" && make -j2 ick)
