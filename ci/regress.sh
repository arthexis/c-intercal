#!/bin/sh
# Execute the upstream check recipes, not just make's unreliable exit code.
set -eu
cd "$1"
export ICKINCLUDEDIR=$PWD ICKCSKELDIR=$PWD ICKSYSDIR=$PWD/pit/lib ICKLIBDIR=$PWD
export PATH="$PWD:$PATH"
opts=${2:--b}
# The 0.30 TARGETS list includes syslib sources and a malformed testcreate
# target. Supply only the executable prerequisites of the test recipe.
targets='beer bubble fft flonck icat interfunge rot13 rot13b pi pow pass quine sort tpk unlambda yapp tests/ais1 tests/ais2 tests/count tests/hello tests/ignorearray tests/ignorret tests/permute tests/sink tests/test1 tests/test2 tests/testonce tests/testsplat tests/whileadd'
targets=$(printf '%s\n' $targets | sed 's|^|pit/|' | tr '\n' ' ')
rm -f $targets
make -j2 -f pit/Makefile ICKENV= ICK=./ick PIT=pit "ICKOPTS=$opts" "TARGETS=$targets" test > regress.log 2>&1 || { tail -60 regress.log; exit 1; }
cat regress.log
if grep -q 'FAILED' regress.log; then exit 1; fi
grep -q 'Tests complete.' regress.log
# The original icat recipe accidentally skips the actual program.
printf 'Hello, sailor!\n' | pit/icat | cmp - pit/icat.chk
