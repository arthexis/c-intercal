#!/bin/sh
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
stock=$(realpath "$1")
candidate=$(realpath "$2")
out=$(realpath "$3")
mkdir -p "$out"
cd "$root"
git show 77ecba8f55872fdb494920d87e347eb0b7fbda78:src/fiddle.c > "$out/previous-fiddle.c"
for op in iselect mingle; do
  ar p "$stock/libick.a" fiddle.o > "$out/stock-$op.o"
  test -s "$out/stock-$op.o"
  objcopy --redefine-sym "ick_$op=stock_$op" --keep-global-symbol="stock_$op" "$out/stock-$op.o"
done
for mode in previous portable dense bmi2 forced; do
  src="$root/src/fiddle.c"; flags=
  case "$mode" in previous) src="$out/previous-fiddle.c";; dense) flags=-DICK_ENABLE_DENSE_SELECT;; bmi2) flags=-DICK_ENABLE_BMI2;; forced) flags="-DICK_ENABLE_BMI2 -DICK_FORCE_PORTABLE";; esac
  gcc -O2 -I"$candidate" -I"$root/src" $flags -c "$src" -o "$out/$mode-fiddle.o"
  benchflags=
  test "$mode" = previous || benchflags=-DTEST_MINGLE_CONST
  for op in select mingle; do
    sym=$op; test "$op" != select || sym=iselect
    gcc -O2 $benchflags "benchmarks/upstream/${op}_contract.c" "$out/stock-$sym.o" "$out/$mode-fiddle.o" "$candidate/libick.a" -o "$out/$mode-$op"
    "$out/$mode-$op"
  done
  for variant in stock candidate; do
    rc=0; "$out/$mode-mingle" "$variant" > "$out/$variant-error.out" 2>"$out/$variant-error.log" || rc=$?
    test "$rc" != 99
    grep -q ICL533I "$out/$variant-error.log"
    printf '%s\n' "$rc" > "$out/$variant-error.status"
  done
  cmp "$out/stock-error.status" "$out/candidate-error.status"
  cmp "$out/stock-error.log" "$out/candidate-error.log"
  benchflags=
  test "$mode" = previous || benchflags=-DTEST_MINGLE_CONST
  gcc -O2 $benchflags benchmarks/upstream/bitwise_bench.c "$out/$mode-fiddle.o" "$candidate/libick.a" -o "$out/$mode-bench"
  "$out/$mode-bench" > "$out/bitwise-$mode.csv"
done
uname -m > "$out/bitwise-architecture.txt"
grep -m1 -E '^(flags|Features)' /proc/cpuinfo > "$out/bitwise-cpu-features.txt" || :
