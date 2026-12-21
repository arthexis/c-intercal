#!/bin/sh
# Build stock and fork trees from the verified C-INTERCAL 0.35 release.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(realpath "$1")
mkdir -p "$work"
sha256=b55e8edc68e2517a067a902766e2f57b97b502553fdcbae2b5ab2463ba58f0e1
archive="$work/upstream.tar.gz"
verify_archive() {
   echo "$sha256  $archive" | sha256sum -c -
}
local_distfile=$(printenv ICK_DISTFILE || true)
if [ -n "$local_distfile" ]; then
   cp "$local_distfile" "$archive"
   verify_archive
else
   verified=0
   for url in https://distcache.freebsd.org/ports-distfiles/intercal-0.35.tar.gz \
              http://www.catb.org/~esr/intercal/intercal-0.35.tar.gz; do
     if curl -fsSL --max-time 45 "$url" -o "$archive" && verify_archive; then
       verified=1
       break
     fi
   done
   test "$verified" = 1
fi
for mode in stock candidate; do
  mkdir "$work/$mode"
  tar -xzf "$work/upstream.tar.gz" -C "$work/$mode" --strip-components=1
  if [ "$mode" = candidate ]; then
    # Overlay the tracked source; the release archive supplies generated build files.
    files=$(git -C "$root" ls-files -- src buildaux/Makefile.am)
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
   touch parser.c parser.h lexer.c oil-oil.c src/oil-oil.c
   make -j2 ick libick.a libickmt.a libickec.a libyuk.a
   test -x ick
   test -f ick-wrap.c
   if [ "$mode" = candidate ]; then grep -q native_arithmetic_prefix src/perpet.c; fi)
done
