# Adaptive array snapshots

Source 5f583a52a25774c7ef324984e72cb3250db7d935.
Admitted -b -OfN programs select adaptive mode. Force-COW remains
available; ICK_DISABLE_ARRAY_COW retains eager semantics. No new ABI.

Payloads below 4096 bytes are copied eagerly. Larger valid arrays
initially share. A 256-slot direct-mapped history keyed by type/index
uses a saturating 0..4 score. Detaching a single saved owner within
four array stash/retrieve epochs is a negative observation. Nested or
older detach and same-backing retrieval reduce the score.
At score >=3 new backing generally uses eager snapshots, with one
sharing probe per 16 eligible attempts. Existing shared backing can
continue sharing. Collisions reset hints, not values. This is an
operation-count lifetime proxy, not elapsed time or global prediction.
Constants are provisional, not tuned per CPU.

Three caches of up to 64 detached objects (stashbox, descriptor,
registry entry); overflow uses ordinary allocation/free. Scalar and
legacy paths unchanged. Caches reset at initialization. Ownership
contract verifies small arrays, repeated mutation, recovery to
read-only sharing, >64 nesting, rank and width, LIFO, ignored
retrieval and input. Generated programs check original diagnostics
and excluded overloading/backtracking. Allocation-failure timing
can differ, as with prior COW.

## Benchmarks

Run array_bench.py --tree CANDIDATE --output REPORT (optionally
--elements 256|65536 and --depth 1|64). 12,800 snapshots per case,
200 rounds of 64 or 12,800 rounds of one. Three unwrapped CPU/RSS
samples; separate linker-instrumented requested bytes and allocation
counts. Independent checksums. Same library in all modes.
adaptive_codegen.py changes only policy activation for the generated
500k STASH/mutate/RETRIEVE benchmark. Local rebuild reused unchanged
optimizer objects after 60s remote cap; CI builds from release source.

Local Cortex-A72 generated small-array CPU ms: eager 186.071,
forced COW 233.489, adaptive 143.504. All RSS medians 1164 KiB.
Large nested read-only: eager 51202 calls / 1678774280 bytes /
1238.606 ms; forced COW 25802 / 958280 / 6.382 ms; adaptive
131 / 135216 / 4.766 ms. Peak RSS 9300/1320/1336 KiB.
Large nested all-write: adaptive 1701.154 ms vs eager 1093.637
and forced COW 1178.590 ms. Large shallow all-write adaptive
232.350 ms vs eager 272.830 and forced COW 680.100 ms.
These shared-host results include wins and losses.

## Page experiment

page_snapshot.c is standalone, not linked into INTERCAL. Explicit
indexed access, 2048 16-bit elements per 4096-byte page, 65537
elements (partial last page), refcounted pages, separate pointer
tables, copy only modified shared page. Same implementation with
one whole-buffer page as control. 100 rounds of 64 snapshots,
read/sparse/dense writes, assertions for restoration and partial
page. page_bench.py measures CPU/RSS and allocation traffic.
Local sparse whole/page CPU 736.827/12.273 ms, bytes
839081486/28061070, peak RSS 9336/1572 KiB. Read-only
3.490/6.636 ms and dense 708.709/901.159 ms.
No contiguous writable pointer compatibility claim; integration
requires separate admission and access/materialization design.
No deployment or downstream pin changes.

## Native CI evidence

Both architecture jobs passed at 5f583a52a25774c7ef324984e72cb3250db7d935. https://github.com/arthexis/c-intercal/actions/runs/47605871749. Tables use median CPU ms; RSS in KiB.

### x86-64 adaptive-codegen.json

| Elements | Depth | Workload | Mode | Allocation calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 23.674 | 1684 |
| 256 | - | generated | cow | - | - | 29.078 | 1684 |
| 256 | - | generated | adaptive | - | - | 17.802 | 1684 |

### x86-64 array-bench.json

| Elements | Depth | Workload | Mode | Allocation calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.1 | 1784 |
| 256 | 1 | read | cow | 38402 | 1331720 | 0.949 | 1784 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 0.906 | 1784 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.122 | 1784 |
| 256 | 1 | one-write | cow | 64002 | 7987720 | 1.256 | 1784 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 0.962 | 1784 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.115 | 1784 |
| 256 | 1 | all-write | cow | 64002 | 7987720 | 1.272 | 1784 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 0.942 | 1784 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 145.013 | 9916 |
| 65536 | 64 | read | cow | 25802 | 958280 | 1.095 | 1912 |
| 65536 | 64 | read | adaptive | 131 | 135216 | 0.883 | 1912 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 144.166 | 9916 |
| 65536 | 64 | one-write | cow | 26202 | 27174280 | 1.708 | 2040 |
| 65536 | 64 | one-write | adaptive | 531 | 26351216 | 1.463 | 2040 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 140.941 | 9916 |
| 65536 | 64 | all-write | cow | 64002 | 1679286280 | 80.623 | 9916 |
| 65536 | 64 | all-write | adaptive | 25731 | 1677959216 | 274.642 | 9916 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 33.937 | 2040 |
| 65536 | 1 | read | cow | 38402 | 1462280 | 1.218 | 1912 |
| 65536 | 1 | read | adaptive | 5 | 131184 | 0.959 | 1912 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 33.525 | 2040 |
| 65536 | 1 | one-write | cow | 64002 | 1679286280 | 36.476 | 2040 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955184 | 35.249 | 2040 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 33.927 | 2040 |
| 65536 | 1 | all-write | cow | 64002 | 1679286280 | 36.687 | 2040 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955184 | 35.869 | 2040 |

### x86-64 page-bench.json

| Elements | Depth | Workload | Mode | Allocation calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.77 | 1768 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.075 | 1768 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 65.762 | 9832 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 1.985 | 2024 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 67.442 | 9768 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 57.729 | 9716 |

### ARM64 adaptive-codegen.json

| Elements | Depth | Workload | Mode | Allocation calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 36.723 | 1428 |
| 256 | - | generated | cow | - | - | 45.837 | 1428 |
| 256 | - | generated | adaptive | - | - | 29.434 | 1428 |

### ARM64 array-bench.json

| Elements | Depth | Workload | Mode | Allocation calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.517 | 1412 |
| 256 | 1 | read | cow | 38402 | 1331720 | 1.367 | 1412 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.347 | 1412 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.556 | 1412 |
| 256 | 1 | one-write | cow | 64002 | 7987720 | 1.769 | 1412 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.368 | 1412 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.57 | 1412 |
| 256 | 1 | all-write | cow | 64002 | 7987720 | 1.776 | 1412 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.394 | 1412 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 154.472 | 9600 |
| 65536 | 64 | read | cow | 25802 | 958280 | 1.521 | 1540 |
| 65536 | 64 | read | adaptive | 131 | 135216 | 1.215 | 1540 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 155.875 | 9604 |
| 65536 | 64 | one-write | cow | 26202 | 27174280 | 2.014 | 1668 |
| 65536 | 64 | one-write | adaptive | 531 | 26351216 | 1.742 | 1668 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 155.253 | 9588 |
| 65536 | 64 | all-write | cow | 64002 | 1679286280 | 75.171 | 9604 |
| 65536 | 64 | all-write | adaptive | 25731 | 1677959216 | 323.229 | 9604 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 29.526 | 1668 |
| 65536 | 1 | read | cow | 38402 | 1462280 | 1.622 | 1540 |
| 65536 | 1 | read | adaptive | 5 | 131184 | 1.308 | 1540 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 29.652 | 1668 |
| 65536 | 1 | one-write | cow | 64002 | 1679286280 | 29.514 | 1664 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955184 | 29.211 | 1668 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 29.618 | 1668 |
| 65536 | 1 | all-write | cow | 64002 | 1679286280 | 29.544 | 1664 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955184 | 29.173 | 1668 |

### ARM64 page-bench.json

| Elements | Depth | Workload | Mode | Allocation calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.997 | 1516 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.325 | 1516 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 68.909 | 9452 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 2.38 | 1768 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 71.401 | 9452 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 68.114 | 9324 |

All prior upstream pit and differential suites passed. No hard performance gates. Large nested dense mutations remain a policy tuning target. No downstream or deployment changes.
