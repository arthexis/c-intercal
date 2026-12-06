# Experimental array snapshots and rank-one access

Source: 5d3291e (runtime/compiler source 0d4e925). COW is admitted
only by the existing closed-program -b -OfN checks, additionally
excluding all operand overloading. IGNORE, backtracking, external
code, threading, dynamic control observers and unsupported libraries
retain the old deep-copy runtime. The generated C macro
ICK_DISABLE_ARRAY_COW disables sharing for paired tests.

No array descriptor ABI change. A private hash registry counts
shared dimension/data pairs; unshared arrays need no entry.
STASH retains the pair, RETRIEVE transfers ownership, ignored
RETRIEVE releases the saved owner, resize releases the old owner,
and writes detach. Registry allocation failure falls back to
ordinary eager copying. Refcount overflow cannot wrap. Legacy
writable access and bulk input detach; rank-one read-only access
does not. Multidimensional reads currently use the legacy accessor
and may conservatively detach. Raw pointers must not survive a
STASH or mutation in this experimental mode; admission excludes
external consumers. No change to the backtracking allocator.

The compiler propagates literal rank-one shape facts through
straight-line blocks and emits direct constant-index reads only
when a dominating resize proves the bound. Labels, control
transfers, RETRIEVE, and unsupported statements kill the facts.
Other rank-one sites use a checked fixed-arity accessor; rank
mismatches and out-of-range subscripts retain ICL241I.
Write bounds still checked, and mutation isolation maintained.
No attempt to fix the legacy integer product overflow behavior
for enormous dimensions, or prove allocation-failure equivalence.
Deferred allocation can change out-of-memory timing.

## Local ARM64 measurements

200 rounds of 64 simultaneous snapshots of 65,536 16-bit elements.
All three workloads verify independent checksums. Same runtime
with sharing disabled/enabled. Each timing is median of three
unwrapped processes, Linux wait4 CPU and peak RSS. Allocation
traffic is a separate run with GNU linker malloc/calloc/realloc
wrappers; requested bytes, not retained bytes. Includes setup.
Cortex-A72 shared host, GCC -O2.

| Workload | Mode | Allocations | Requested bytes | CPU ms | Peak RSS KiB |
|---|---|---:|---:|---:|---:|
| Read-only | Eager | 51202 | 1678774280 | 1341.955 | 9356 |
| Read-only | COW | 25802 | 955080 | 6.956 | 1336 |
| One write per round | Eager | 51202 | 1678774280 | 1265.346 | 9300 |
| One write per round | COW | 26202 | 27171080 | 16.185 | 1464 |
| Every snapshot mutated | Eager | 51202 | 1678774280 | 1044.547 | 9300 |
| Every snapshot mutated | COW | 64002 | 1679081480 | 1152.225 | 9356 |

Read-heavy snapshots win substantially; mutation after every
snapshot is slower and allocates more registry metadata. These are
runtime microbenchmarks, not complete program or universal speedups.
No hard performance gates. Raw samples retained.

Run benchmarks/upstream/array_bench.py --tree CANDIDATE --output REPORT.
The direct ownership contract and nine generated-program fixtures
passed locally (including forced eager fallback, both element widths,
nested LIFO, resize, ignore, invalid bounds/rank, binary input and
5,040 output lines of upstream backtracking with a stashed array).
No deployment or downstream pin changes.

A local complete INTERCAL program negative control uses
source("stash",20000,batches=25) from benchmarks/ick_source.py
(500,000 snapshot/mutate/retrieve iterations, 256 tails).
Generate C with -b -OfN, link twice with GCC -O2 and the same
candidate libick.a; define ICK_DISABLE_ARRAY_COW for eager mode.
Three uninstrumented runs per mode using benchmarks/measure.c;
all outputs matched benchmarks/run.py expected("stash",500000).
CPU medians: eager 179.212 ms, COW 223.811 ms (+24.9%).
See generated-stash.json. The next experiment should evaluate a
size/lifetime heuristic or an independently selectable policy;
do not assume sharing is advantageous for every array.

## Native cross-architecture CI

Both native runners passed at PR head 5d3291efb037a3c4a0a119712af18e23f1993a1f. [CI](https://github.com/arthexis/c-intercal/actions/runs/47604973601). Same workload, paired runtime modes, three samples per mode.

| Architecture | Workload | Mode | Allocations | Requested bytes | CPU ms | Peak RSS KiB |
|---|---|---|---:|---:|---:|---:|
| x86-64 | read | stock | 51202 | 1678774280 | 209.747 | 9652 |
| x86-64 | read | cow | 25802 | 955080 | 1.654 | 1724 |
| x86-64 | one-write | stock | 51202 | 1678774280 | 215.625 | 9652 |
| x86-64 | one-write | cow | 26202 | 27171080 | 2.322 | 1852 |
| x86-64 | all-write | stock | 51202 | 1678774280 | 210.207 | 9652 |
| x86-64 | all-write | cow | 64002 | 1679081480 | 89.062 | 9652 |
| ARM64 | read | stock | 51202 | 1678774280 | 142.470 | 9472 |
| ARM64 | read | cow | 25802 | 955080 | 1.446 | 1536 |
| ARM64 | one-write | stock | 51202 | 1678774280 | 142.636 | 9472 |
| ARM64 | one-write | cow | 26202 | 27171080 | 1.965 | 1656 |
| ARM64 | all-write | stock | 51202 | 1678774280 | 143.171 | 9472 |
| ARM64 | all-write | cow | 64002 | 1679081480 | 72.118 | 9472 |

All existing upstream pit and differential tests also passed. All-write is faster on both hosted runners but slower on the local Cortex-A72; no universal speed claim. No deployment or downstream pin changes.
