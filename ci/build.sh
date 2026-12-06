#!/bin/sh
# Build two disposable release trees from the verified 0.30 archive.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(realpath "$1")
mkdir -p "$work"
curl -fsSL --max-time 60 https://deb.debian.org/debian/pool/main/i/intercal/intercal_0.30.orig.tar.gz -o "$work/upstream.tar.gz"
echo "b38b62a61a3cb5b0d3ce9f2d09c97bd74796979d532615073025a7fff6be1715  $work/upstream.tar.gz" | sha256sum -c -
for mode in stock candidate; do
  mkdir "$work/$mode"
  tar -xzf "$work/upstream.tar.gz" -C "$work/$mode" --strip-components=1
  if [ "$mode" = candidate ]; then
    # Overlay only tracked source changes; the archive supplies generated build files.
    files=$(git -C "$root" diff --name-only 0.30 HEAD -- src buildaux/Makefile.am)
    test -n "$files"
    for f in $files; do
      cp "$root/$f" "$work/$mode/$f"
    done
    # Keep the generated distribution manifest in sync without autoreconf.
    sed -i 's/EXTRA_DIST = pit etc BUGS/EXTRA_DIST = src\/native-syslib.h src\/array-pages.h pit etc BUGS/' "$work/$mode/buildaux/Makefile.in"
    touch "$work/$mode/buildaux/Makefile.in"
  fi
  (cd "$work/$mode"
   YACC='' LEX='' ./configure CFLAGS='-O2 -fcommon'
   for h in ick_bool.h ick_ec.h ick_lose.h fiddle.h yuk.h; do ln -sf "src/$h" "$h"; done
   for f in ick-wrap.c pickwrap.c; do ln -sf "src/$f" "$f"; done
   ln -sf src/parser.y parser.y
   ln -sf src/lexer.l lexer.l
   cp prebuilt/parser.c prebuilt/parser.h prebuilt/lexer.c prebuilt/oil-oil.c .
   cp prebuilt/oil-oil.c src/oil-oil.c
   if [ "$mode" = candidate ]; then
     # The archived generated parser must match the lexer ABI.
     sed -i 's/extern int yyerror(const char\*);/extern void yyerror(const char*);/' parser.c
   fi
   touch parser.c parser.h lexer.c oil-oil.c src/oil-oil.c
   make -j2 ick libick.a libickmt.a libickec.a libyuk.a
   test -x ick
   test -f ick-wrap.c
   if [ "$mode" = candidate ]; then grep -q native_arithmetic_prefix src/perpet.c; fi)
done
