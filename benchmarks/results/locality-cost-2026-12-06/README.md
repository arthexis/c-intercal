# Reduce automatic locality instrumentation cost

Baseline ce9b84956a8b4bea7371720ff554ac6d957edb9e.
Automatic storage remains an explicit generated-C opt-in.

Compiler proof: scan every RESIZE in the closed graph, including
appended library tuples, using internal array indices. If every
possible shape is rank-one with a positive literal dimension below
32 KiB, use a checked small-array accessor. RETRIEVE restores only
shapes originating in those assignments. Unknown/dynamic shapes
reject the proof. When all arrays qualify, omit automatic activation.
Literal rank-one mutation sites supply their exact page number when
within the supported 64-page range; runtime bounds and ownership
checks remain. This proves a site, not future workload density.
ICK_DISABLE_LOCALITY_PROOF restores ordinary small-array access and
auto activation for the benchmark control.

Runtime: only snapshot/bulk observations initialize tracking.
Writes lookup existing bounded history without initializing it.
Resize clears history; RETRIEVE ends a sample. Count distinct pages
only to the sparse threshold. A dense observation with low score
skips seven subsequent snapshot intervals, then samples again.
A high score and prior nested observation permit promotion at the
next outermost STASH; this avoids repeated contiguous root conversion.
Hints remain nonsemantic; no change to descriptor ABI or admission.

## Local ARM64 evidence

Cortex-A72, shared host. Same 500k generated 256-element STASH
workload: eager 192.870 ms, adaptive 183.761, auto 185.804,
auto with small-array proof disabled 206.644. Identical .text
sections for adaptive and automatic prove no extra generated
machine code in this workload (timing variation remains).
Mixed small/large and dynamic shape tests passed. Direct transition
contract additionally verifies retention across sparse rounds,
recovery after dense cooldown, and reset after same-shape resize.

Matched prior/current runtime experiment, same array_bench.c,
same supporting library, compile both cesspool.c objects with GCC
-O2 and matching headers. Prior source is extracted from pinned
baseline commit. Three alternating samples, separate allocation
instrumentation, independent checksums. 12,800 snapshots of 128KiB:

| Workload | Prior CPU ms | Current CPU ms | Prior alloc calls | Current alloc calls |
|---|---:|---:|---:|---:|
| Read | 7.928 | 7.860 | 131 | 131 |
| Sparse | 104.933 | 52.159 | 44929 | 38595 |
| Dense | 1461.186 | 1394.343 | 63999 | 63999 |

Sparse requested bytes 108367784 -> 57229568, peak RSS 1964 ->
1788 KiB. Dense traffic unchanged, CPU still higher than the best
contiguous policy in separate local measurements. No universal
performance claim, no timing gate. No allocation-failure timing
equivalence claim. No deployment or Intercaller changes.
