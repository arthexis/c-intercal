#!/bin/sh
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
stock=$(realpath "$1")
candidate=$(realpath "$2")
out=$(realpath "$3")
mkdir -p "$out"
cd "$root"
for mode in "$stock" "$candidate"; do
  gcc -O2 -I"$mode" benchmarks/upstream/stash_contract.c "$mode/libick.a" -o "$out/stash-contract"
  "$out/stash-contract"
done
ar p "$stock/libick.a" fiddle.o > "$out/stock-select.o"
test -s "$out/stock-select.o"
objcopy --redefine-sym ick_iselect=stock_iselect --keep-global-symbol=stock_iselect "$out/stock-select.o"
gcc -O2 benchmarks/upstream/select_contract.c "$out/stock-select.o" "$candidate/libick.a" -o "$out/select-contract"
"$out/select-contract"
export ICKINCLUDEDIR="$candidate" ICKCSKELDIR="$candidate" ICKLIBDIR="$candidate" ICKSYSDIR="$candidate/pit/lib"
python3 ci/fixed_come_from.py "$candidate"
for part in positive negative deep options; do
  python3 benchmarks/upstream/compiler_contract.py --source "$candidate" --ick "$candidate/ick" --include "$candidate" --lib "$candidate" --syslib "$candidate/pit/lib/syslib.i" --part "$part" --output "$out/contract-$part.json"
done
for mode in '' --mixed; do
  name=expanded
  test -z "$mode" || name=mixed
  python3 benchmarks/upstream/expanded_contract.py --ick "$candidate/ick" --include "$candidate" --lib "$candidate" --syslib "$candidate/pit/lib/syslib.i" $mode --output "$out/$name.json"
done
python3 benchmarks/upstream/alias_contract.py --ick "$candidate/ick" --include "$candidate" --lib "$candidate" --syslib "$candidate/pit/lib/syslib.i" --source "$candidate" --output "$out/alias-contract.json"
