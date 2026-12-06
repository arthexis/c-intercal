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

## Native CI evidence

Both native runners passed at 420cd5b48bf490ec1bc5d5e450177930b1e4238e. [CI](https://github.com/arthexis/c-intercal/actions/runs/47619827680). 18 generated fixtures in seven configurations, all previous contracts, plus actual storage transitions. Source unchanged at 7607a54. Three samples per mode, median CPU ms, RSS KiB.

### x86-64: adaptive-codegen.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 24.252 | 1816 |
| 256 | - | generated | cow | - | - | 31.489 | 1816 |
| 256 | - | generated | adaptive | - | - | 21.725 | 1816 |
| 256 | - | generated | auto | - | - | 21.69 | 1816 |
| 256 | - | generated | auto-unproved | - | - | 25.737 | 1816 |

### x86-64: array-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.233 | 1792 |
| 256 | 1 | read | cow | 38402 | 1434120 | 1.087 | 1920 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.138 | 1792 |
| 256 | 1 | read | page | 25604 | 6656584 | 1.131 | 1920 |
| 256 | 1 | read | auto | 25604 | 6656584 | 1.186 | 1792 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.274 | 1792 |
| 256 | 1 | one-write | cow | 64002 | 8090120 | 1.438 | 1920 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.228 | 1792 |
| 256 | 1 | one-write | page | 25604 | 6656584 | 1.208 | 1792 |
| 256 | 1 | one-write | auto | 25604 | 6656584 | 1.271 | 1920 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.244 | 1920 |
| 256 | 1 | all-write | cow | 64002 | 8090120 | 1.423 | 1920 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.204 | 1792 |
| 256 | 1 | all-write | page | 25604 | 6656584 | 1.206 | 1792 |
| 256 | 1 | all-write | auto | 25604 | 6656584 | 1.25 | 1920 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 140.534 | 9924 |
| 65536 | 64 | read | cow | 25802 | 959880 | 1.358 | 2048 |
| 65536 | 64 | read | adaptive | 131 | 135224 | 1.198 | 2048 |
| 65536 | 64 | read | page | 25764 | 4186664 | 2.363 | 2176 |
| 65536 | 64 | read | auto | 131 | 135224 | 1.289 | 2048 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 143.578 | 9924 |
| 65536 | 64 | one-write | cow | 26202 | 27175880 | 1.903 | 2176 |
| 65536 | 64 | one-write | adaptive | 531 | 26351224 | 1.727 | 2176 |
| 65536 | 64 | one-write | page | 25964 | 5007464 | 2.336 | 2176 |
| 65536 | 64 | one-write | auto | 531 | 26351224 | 1.85 | 2176 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 143.836 | 9924 |
| 65536 | 64 | all-write | cow | 64002 | 1679388680 | 82.627 | 9924 |
| 65536 | 64 | all-write | adaptive | 63999 | 1679388536 | 78.837 | 9924 |
| 65536 | 64 | all-write | page | 38564 | 56717864 | 3.593 | 2432 |
| 65536 | 64 | all-write | auto | 38595 | 57229568 | 3.849 | 2436 |
| 65536 | 64 | dense | stock | 51202 | 1678774280 | 145.608 | 9924 |
| 65536 | 64 | dense | cow | 64002 | 1679388680 | 83.552 | 9924 |
| 65536 | 64 | dense | adaptive | 63999 | 1679388536 | 83.658 | 9924 |
| 65536 | 64 | dense | page | 435364 | 1685185064 | 93.733 | 10240 |
| 65536 | 64 | dense | auto | 63999 | 1679388536 | 83.421 | 9924 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 33.733 | 2048 |
| 65536 | 1 | read | cow | 38402 | 1564680 | 1.495 | 1920 |
| 65536 | 1 | read | adaptive | 5 | 131192 | 1.366 | 1920 |
| 65536 | 1 | read | page | 25638 | 4182632 | 2.225 | 2176 |
| 65536 | 1 | read | auto | 5 | 131192 | 1.5 | 2048 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 34.282 | 2048 |
| 65536 | 1 | one-write | cow | 64002 | 1679388680 | 33.904 | 2048 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955192 | 33.702 | 2172 |
| 65536 | 1 | one-write | page | 38438 | 56713832 | 2.897 | 2176 |
| 65536 | 1 | one-write | auto | 25605 | 1677955192 | 33.78 | 2172 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 33.84 | 2048 |
| 65536 | 1 | all-write | cow | 64002 | 1679388680 | 34.051 | 2048 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955192 | 33.743 | 2172 |
| 65536 | 1 | all-write | page | 38438 | 56713832 | 2.862 | 2176 |
| 65536 | 1 | all-write | auto | 25605 | 1677955192 | 33.958 | 2048 |

### x86-64: page-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.741 | 1768 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.084 | 1768 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 65.11 | 9832 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 1.97 | 2024 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 68.463 | 9832 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 58.346 | 9716 |

### ARM64: adaptive-codegen.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 38.324 | 1436 |
| 256 | - | generated | cow | - | - | 48.206 | 1372 |
| 256 | - | generated | adaptive | - | - | 32.839 | 1420 |
| 256 | - | generated | auto | - | - | 32.867 | 1436 |
| 256 | - | generated | auto-unproved | - | - | 39.601 | 1436 |

### ARM64: array-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.644 | 1420 |
| 256 | 1 | read | cow | 38402 | 1434120 | 1.39 | 1420 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.572 | 1420 |
| 256 | 1 | read | page | 25604 | 6656584 | 1.639 | 1420 |
| 256 | 1 | read | auto | 25604 | 6656584 | 1.666 | 1420 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.73 | 1420 |
| 256 | 1 | one-write | cow | 64002 | 8090120 | 1.906 | 1420 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.62 | 1420 |
| 256 | 1 | one-write | page | 25604 | 6656584 | 1.742 | 1420 |
| 256 | 1 | one-write | auto | 25604 | 6656584 | 1.762 | 1420 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.702 | 1420 |
| 256 | 1 | all-write | cow | 64002 | 8090120 | 1.924 | 1420 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.639 | 1420 |
| 256 | 1 | all-write | page | 25604 | 6656584 | 1.738 | 1420 |
| 256 | 1 | all-write | auto | 25604 | 6656584 | 1.746 | 1420 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 144.94 | 9604 |
| 65536 | 64 | read | cow | 25802 | 959880 | 1.767 | 1548 |
| 65536 | 64 | read | adaptive | 131 | 135224 | 1.504 | 1548 |
| 65536 | 64 | read | page | 25764 | 4186664 | 2.878 | 1804 |
| 65536 | 64 | read | auto | 131 | 135224 | 1.694 | 1548 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 144.566 | 9612 |
| 65536 | 64 | one-write | cow | 26202 | 27175880 | 2.216 | 1676 |
| 65536 | 64 | one-write | adaptive | 531 | 26351224 | 1.98 | 1676 |
| 65536 | 64 | one-write | page | 25964 | 5007464 | 2.872 | 1804 |
| 65536 | 64 | one-write | auto | 531 | 26351224 | 2.168 | 1672 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 144.201 | 9612 |
| 65536 | 64 | all-write | cow | 64002 | 1679388680 | 74.074 | 9600 |
| 65536 | 64 | all-write | adaptive | 63999 | 1679388536 | 74.584 | 9612 |
| 65536 | 64 | all-write | page | 38564 | 56717864 | 4.898 | 2060 |
| 65536 | 64 | all-write | auto | 38595 | 57229568 | 5.443 | 2052 |
| 65536 | 64 | dense | stock | 51202 | 1678774280 | 149.936 | 9612 |
| 65536 | 64 | dense | cow | 64002 | 1679388680 | 81.603 | 9612 |
| 65536 | 64 | dense | adaptive | 63999 | 1679388536 | 82.308 | 9612 |
| 65536 | 64 | dense | page | 435364 | 1685185064 | 85.167 | 9868 |
| 65536 | 64 | dense | auto | 63999 | 1679388536 | 82.685 | 9612 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 29.758 | 1676 |
| 65536 | 1 | read | cow | 38402 | 1564680 | 1.894 | 1548 |
| 65536 | 1 | read | adaptive | 5 | 131192 | 1.73 | 1548 |
| 65536 | 1 | read | page | 25638 | 4182632 | 2.682 | 1792 |
| 65536 | 1 | read | auto | 5 | 131192 | 1.964 | 1548 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 29.795 | 1676 |
| 65536 | 1 | one-write | cow | 64002 | 1679388680 | 30.82 | 1676 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955192 | 29.831 | 1676 |
| 65536 | 1 | one-write | page | 38438 | 56713832 | 3.981 | 1804 |
| 65536 | 1 | one-write | auto | 25605 | 1677955192 | 30.227 | 1676 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 29.831 | 1676 |
| 65536 | 1 | all-write | cow | 64002 | 1679388680 | 30.764 | 1676 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955192 | 29.931 | 1676 |
| 65536 | 1 | all-write | page | 38438 | 56713832 | 4.054 | 1804 |
| 65536 | 1 | all-write | auto | 25605 | 1677955192 | 30.211 | 1676 |

### ARM64: page-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.92 | 1516 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.266 | 1516 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 62.372 | 9452 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 2.32 | 1772 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 64.06 | 9452 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 64.315 | 9328 |

Both runners confirm no extra machine code for the proved-small workload. Mixed and unknown dimensions remain checked. Automatic policy is still opt-in; locality history is deliberately bounded. No deployment or Intercaller changes.

## Matched runtime comparison on native runners

Both jobs passed at 7607a5474200cacbd491b3cc5d39d043b8f7815f. [CI](https://github.com/arthexis/c-intercal/actions/runs/47620006626). Same compiler/runtime source as above. Three alternating samples, checksum verification, separate allocation instrumentation.

| Architecture | Workload | Mode | Allocations | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---:|---:|---:|---:|
| x86-64 | read | prior | 131 | 135224 | 1.344 | 2044 |
| x86-64 | read | current | 131 | 135224 | 1.275 | 2048 |
| x86-64 | all-write | prior | 44929 | 108367784 | 5.312 | 2560 |
| x86-64 | all-write | current | 38595 | 57229568 | 3.874 | 2440 |
| x86-64 | dense | prior | 63999 | 1679388536 | 84.846 | 9920 |
| x86-64 | dense | current | 63999 | 1679388536 | 85.219 | 9924 |
| ARM64 | read | prior | 131 | 135224 | 1.147 | 1548 |
| ARM64 | read | current | 131 | 135224 | 1.153 | 1548 |
| ARM64 | all-write | prior | 44929 | 108367784 | 4.590 | 2172 |
| ARM64 | all-write | current | 38595 | 57229568 | 3.626 | 2052 |
| ARM64 | dense | prior | 63999 | 1679388536 | 50.599 | 9612 |
| ARM64 | dense | current | 63999 | 1679388536 | 50.287 | 9612 |
