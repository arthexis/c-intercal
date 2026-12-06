#!/bin/sh
# Host code generators run natively; only emitter and runtime target WASM.
# Usage: build.sh <native candidate tree> <browsercc sysroot.tar> <output>
set -eu
tree=$(realpath "$1")
sysroot=$(realpath "$2")
out=$(realpath "$3")
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$tree"
mkdir "$work/sysroot" "$work/data"
tar -xf "$sysroot" -C "$work/sysroot"
cp src/ick-wrap.c "$work/data/"
cp pit/lib/*.*i "$work/data/"
# Keep the conventional native build byte-for-byte unchanged. WASM requires
# exact function signatures and single definitions; apply the two compatibility
# adaptations only to temporary copies of the translation units it compiles.
python3 - "$work" <<'PYCODE'
from pathlib import Path
import sys
work=Path(sys.argv[1])
for src,old,new in (
    ("src/perpet.c","int yydebug;","extern int yydebug;"),
    ("parser.c","extern int yyerror(const char*);","extern void yyerror(const char*);"),
):
    source=Path(src).read_text()
    if source.count(old)!=1:
        raise SystemExit("WASM ABI adapter needs review: "+src)
    (work/Path(src).name).write_text(source.replace(old,new))
PYCODE
emcc -O0 -g2 -Wl,--fatal-warnings -fno-common -Wno-implicit-function-declaration -I. -Isrc \
  -DYYDEBUG -DICK_HAVE_STDINT_H=1 \
  '-DICKCSKELDIR="/ick-data"' '-DICKSYSDIR="/ick-data"' \
  src/feh2.c src/dekludge.c src/ick_lose.c src/fiddle.c "$work/perpet.c" \
  src/uncommon.c "$work/parser.c" lexer.c oilout*.c \
  -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=web,worker,node \
  -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=268435456 \
  -sSTACK_SIZE=1048576 -sEXIT_RUNTIME=1 \
  -sEXPORTED_RUNTIME_METHODS=FS,callMain \
  --embed-file "$work/data@/ick-data" -o "$out/ick.mjs"
mkdir -p "$out/runtime"
# Runtime objects use the same wasi-libc sysroot as in-browser Clang.
for src in src/cesspool.c src/ick_lose.c src/fiddle.c \
    src/arrgghh.c src/clc-cset.c src/uncommon.c atari.c baudot.c ebcdic.c latin1.c; do
  clang-18 --target=wasm32-wasi --sysroot="$work/sysroot" -fwasm-exceptions -mllvm -wasm-enable-sjlj -O1 -fno-common \
    -Wno-implicit-function-declaration -I. -Isrc -DICK_HAVE_STDINT_H=1 \
    -D_WASI_EMULATED_SIGNAL -c "$src" -o "$work/$(basename "$src" .c).o"
done
llvm-ar-18 rcs "$out/runtime/libick.a" "$work"/*.o
for h in abcess.h src/fiddle.h src/ick_lose.h src/ick_bool.h src/ick_ec.h src/yuk.h; do
  cp "$h" "$out/runtime/"
done
