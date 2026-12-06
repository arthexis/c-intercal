# Cumulative compiler review
Baseline d55ec7495d005525add75ed5b5445ec2a906ba0c; candidate
ffb9785c95318b72c4a569d717cb33b5bc397af6. No downstream changes.

compare.py now includes arithmetic, control, alias, arrays, stash,
and Eratosthenes sieve. Five implementations: GCC -O2 C, CPython,
pristine 0.30 -b -Of, candidate -b -Of, candidate -b -OfN.
Arrays use 25 batches of 20,000 elements, matching the INTERCAL
source and independent modulo-65536 checksum. Other loops use 500k
iterations. Sieve emits all primes <65536 and is checked by the
independent oracle. Three rotated samples including startup, Linux
wait4 CPU and RSS. Array/sieve have an additional generated-C
ICK_DISABLE_UNIQUE_ARRAY negative control, same runtime. These are
specific algorithmic comparisons, not general language rankings.

Initial profiles use -pg generated C and instrumented cesspool/fiddle
objects linked with the remaining candidate library. 500k loops,
coarse 10ms flat samples and call counts. Post-change profile harness
uses 5M loops (sieve remains 65536) and checks every output. Profiling
overheads and short sieve sample limit accuracy; call counts more
reliable than fractional CPU attribution. No hardware counters
available locally. All raw reports retained.

## Implemented improvements
Scalar transfers only in closed admitted user statements, with
proven-unbound target and literal or proven-unbound RHS of known
width. Keep actual ignore guard; general assignment remains for
callback expressions, width narrowing and excluded programs.
Remove syslib callback identity checks only for provably unbound
registers. Keep all ignore, stack and checked-overflow guards and
fallback for bound registers. Recognize (x~x)~#1 for the same
proven-unbound scalar, preserving callback side effects by exclusion.
Alias contracts include rebind, stash/retrieve, reverse expression,
IGNORE, wide aliases, and backtracking; new indirect syslib mutation
fixture oracle independently verified against pristine compiler:
the indirectly modified target becomes 1, not its initial 9.

Snapshot-free array proof scans all STASH statements in the entire
closed graph, including library. No sharing or pages can exist for
those arrays; checked rank-one access avoids runtime COW policy.
All other shapes/accesses remain checked; excluded programs retain
legacy path. Mixed snapshot-free and stashed arrays, dynamic shape,
invalid rank and invalid index contracts. No ABI change.

Local ARM64 matched alias (same candidate runtime; saved baseline
compiler vs new compiler) five alternating samples: 98.876 ->
44.128 ms (2.24x). Snapshot-free array matched control: 52.081 ->
34.831 ms (1.50x); sieve 27.443 -> 23.488 ms (1.17x).
Local rebuild reused unchanged generated optimizer objects after
remote command timeout; native CI clean builds validate source.
No allocation-failure equivalence claim. Automatic pages remain
opt-in. No timing gates, no deployment.

## Native CI results

Both runners passed at ffb9785c95318b72c4a569d717cb33b5bc397af6. [CI](https://github.com/arthexis/c-intercal/actions/runs/47642336726). Median CPU ms, including startup.

| Architecture | Workload | C | CPython | Pristine -Of | Fork -Of | Fork -OfN | Speedup vs pristine |
|---|---|---:|---:|---:|---:|---:|---:|
| x86-64 | arithmetic | 1.488 | 40.707 | 161.528 | 124.872 | 3.202 | 50.45x |
| x86-64 | control | 0.638 | 31.360 | 104.278 | 82.995 | 2.548 | 40.93x |
| x86-64 | alias | 1.450 | 40.521 | 681.724 | 393.707 | 6.381 | 106.84x |
| x86-64 | arrays | 1.488 | 74.637 | 222.146 | 183.413 | 6.416 | 34.62x |
| x86-64 | stash | 14.752 | 116.787 | 190.755 | 155.517 | 22.141 | 8.62x |
| x86-64 | sieve | 0.895 | 23.709 | 38.314 | 29.681 | 4.048 | 9.46x |
| ARM64 | arithmetic | 1.740 | 63.537 | 205.283 | 151.591 | 4.586 | 44.76x |
| ARM64 | control | 1.406 | 40.629 | 135.980 | 100.843 | 2.874 | 47.31x |
| ARM64 | alias | 1.724 | 64.134 | 666.054 | 553.928 | 8.758 | 76.05x |
| ARM64 | arrays | 1.864 | 127.472 | 280.860 | 215.028 | 7.740 | 36.29x |
| ARM64 | stash | 8.208 | 177.069 | 244.606 | 201.952 | 33.545 | 7.29x |
| ARM64 | sieve | 1.023 | 33.542 | 45.073 | 34.128 | 6.273 | 7.19x |

All prior upstream regressions, alias and array contracts passed. No deployment or downstream changes.
