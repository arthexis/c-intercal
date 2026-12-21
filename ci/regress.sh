#!/bin/sh
# Execute the upstream check recipes, not just make's unreliable exit code.
set -eu
cd "$1"
export ICKINCLUDEDIR=$PWD ICKCSKELDIR=$PWD ICKSYSDIR=$PWD/pit/lib ICKLIBDIR=$PWD
export PATH="$PWD:$PATH"
opts=${2:--b}
# Keep the executable prerequisites explicit: the distribution's
# TARGETS also includes support files that are not test executables.
targets='beer bubble fft flonck icat interfunge rot13 rot13b pi pow pass quine sort tpk unlambda yapp tests/ais1 tests/ais2 tests/count tests/hello tests/ignorearray tests/ignorret tests/permute tests/sink tests/test1 tests/test2 tests/testonce tests/testsplat tests/whileadd'
targets=$(printf '%s\n' $targets | sed 's|^|pit/|' | tr '\n' ' ')
rm -f $targets
make -j2 -f pit/Makefile ICKENV= ICK=./ick PIT=pit "ICKOPTS=$opts" "TARGETS=$targets" test > regress.log 2>&1 || { tail -60 regress.log; exit 1; }
cat regress.log
if grep -q 'FAILED' regress.log; then exit 1; fi
grep -q 'Tests complete.' regress.log
# The original icat recipe accidentally skips the actual program.
printf 'Hello, sailor!\n' | pit/icat | cmp - pit/icat.chk
# The 0.35 release includes these examples and expected outputs; its pit
# test target does not invoke them.
./ick $opts pit/hello.i
./ick $opts pit/fib.i
pit/hello | cmp - pit/hello.chk
pit/fib | cmp - pit/fib.chk
