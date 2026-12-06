# Experimental automatic array storage

Source fa42492117bc16bcd8551dd7e72567acf3b10e9b.
Baseline 888e759eec49a59e305f7c704b9a5411f02e26d2.
Generated C -DICK_AUTO_ARRAY_STORAGE is explicit opt-in; existing
closed non-overloaded -b -OfN admission still applies. Forced eager
takes precedence. Default adaptive and forced-page modes unchanged.

Auto uses a 256-entry direct-mapped non-owning descriptor history,
limited to rank-one payloads 32..256 KiB (at most 64 4KiB pages).
Shape size changes or collisions reset the history. Track exact
distinct page bitmap between snapshot observations. Nonzero density
<=25% increments a saturating score (max 8), zero decrements 1,
higher density decrements 3. Promote unique contiguous backing at
score >=3 and a bounded scan finding same-variable nested STASH.
Retain existing pages at score >=2. Demotion materializes only the
current owner; old snapshots retain their own backing. Raw writable
access and bulk input mark dense and materialize; normal binary
output streams directly from pages without copying. CLC fallback
still materializes. Small and unsupported arrays follow the existing
eager/whole-buffer policy. Larger arrays remain contiguous in auto
mode; this is a deliberately restricted experiment. No ABI change.
History is an optimization hint, not ownership state or a proof of
future locality. Allocation failure timing may differ.

Direct transition contract checks small eager, read-only sharing,
promotion after sparse writes, dense demotion with live old page
snapshots, re-promotion, raw materialization and full LIFO values.
Generated differential fixtures compare seven modes including forced
fallback and auto; direct contracts check actual representations.
Dense benchmark writes and validates one element in every page;
sparse writes one element per snapshot. CPU/RSS medians of three
runs; separate linker-instrumented allocation totals; independent
checksums. No timing-based gate. See array_bench.py, adaptive_codegen.py.
Local combined benchmark and full codegen command exceeded remote
60s cap; per-workload reruns retained, native CI handles full suite.

Local ARM64 shared Cortex-A72: sparse auto 92.109 ms, 108367784
requested bytes, RSS 1908 KiB; eager 1955.750 ms, 1678774280 bytes,
RSS 9296 KiB. Dense auto 1695.408 ms versus eager 1319.656 ms,
adaptive 1406.686 ms, forced pages 1969.874 ms. Small generated
auto 211.829 ms vs eager 198.077 ms, adaptive 189.645 ms.
Tracking overhead remains visible in negative controls; do not
enable by default. No deployment or Intercaller dependency changes.

## Native CI

Both native jobs passed at fa42492117bc16bcd8551dd7e72567acf3b10e9b. [CI](https://github.com/arthexis/c-intercal/actions/runs/47608268112). 16 generated fixtures in seven modes. Direct transition and prior regression suites passed. CPU median ms, peak RSS KiB.

### x86-64: adaptive-codegen.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 36.875 | 1816 |
| 256 | - | generated | cow | - | - | 47.0 | 1812 |
| 256 | - | generated | adaptive | - | - | 35.141 | 1816 |
| 256 | - | generated | auto | - | - | 39.745 | 1816 |

### x86-64: array-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.581 | 1660 |
| 256 | 1 | read | cow | 38402 | 1434120 | 1.309 | 1660 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.551 | 1660 |
| 256 | 1 | read | page | 25604 | 6656584 | 1.54 | 1660 |
| 256 | 1 | read | auto | 25604 | 6656584 | 1.646 | 1660 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.636 | 1660 |
| 256 | 1 | one-write | cow | 64002 | 8090120 | 1.888 | 1660 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.63 | 1788 |
| 256 | 1 | one-write | page | 25604 | 6656584 | 1.652 | 1656 |
| 256 | 1 | one-write | auto | 25604 | 6656584 | 1.784 | 1660 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.623 | 1660 |
| 256 | 1 | all-write | cow | 64002 | 8090120 | 1.855 | 1660 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.606 | 1788 |
| 256 | 1 | all-write | page | 25604 | 6656584 | 1.59 | 1660 |
| 256 | 1 | all-write | auto | 25604 | 6656584 | 1.774 | 1660 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 175.817 | 9920 |
| 65536 | 64 | read | cow | 25802 | 959880 | 1.574 | 1788 |
| 65536 | 64 | read | adaptive | 131 | 135224 | 1.404 | 1916 |
| 65536 | 64 | read | page | 25764 | 4186664 | 2.738 | 2044 |
| 65536 | 64 | read | auto | 131 | 135224 | 1.655 | 1788 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 176.815 | 9920 |
| 65536 | 64 | one-write | cow | 26202 | 27175880 | 2.278 | 2044 |
| 65536 | 64 | one-write | adaptive | 531 | 26351224 | 2.129 | 1916 |
| 65536 | 64 | one-write | page | 25964 | 5007464 | 2.761 | 2044 |
| 65536 | 64 | one-write | auto | 531 | 26351224 | 2.356 | 2044 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 175.872 | 9920 |
| 65536 | 64 | all-write | cow | 64002 | 1679388680 | 95.567 | 9920 |
| 65536 | 64 | all-write | adaptive | 63999 | 1679388536 | 94.895 | 9920 |
| 65536 | 64 | all-write | page | 38564 | 56717864 | 4.541 | 2300 |
| 65536 | 64 | all-write | auto | 44929 | 108367784 | 6.803 | 2432 |
| 65536 | 64 | dense | stock | 51202 | 1678774280 | 181.849 | 9920 |
| 65536 | 64 | dense | cow | 64002 | 1679388680 | 101.141 | 9920 |
| 65536 | 64 | dense | adaptive | 63999 | 1679388536 | 101.292 | 9920 |
| 65536 | 64 | dense | page | 435364 | 1685185064 | 101.451 | 10108 |
| 65536 | 64 | dense | auto | 63999 | 1679388536 | 102.756 | 9920 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 42.135 | 1916 |
| 65536 | 1 | read | cow | 38402 | 1564680 | 1.785 | 1788 |
| 65536 | 1 | read | adaptive | 5 | 131192 | 1.62 | 1788 |
| 65536 | 1 | read | page | 25638 | 4182632 | 2.655 | 2044 |
| 65536 | 1 | read | auto | 5 | 131192 | 2.07 | 1788 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 42.579 | 1916 |
| 65536 | 1 | one-write | cow | 64002 | 1679388680 | 42.425 | 1916 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955192 | 42.087 | 1916 |
| 65536 | 1 | one-write | page | 38438 | 56713832 | 3.642 | 2044 |
| 65536 | 1 | one-write | auto | 25605 | 1677955192 | 42.387 | 1916 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 42.343 | 1916 |
| 65536 | 1 | all-write | cow | 64002 | 1679388680 | 45.512 | 1916 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955192 | 42.187 | 1916 |
| 65536 | 1 | all-write | page | 38438 | 56713832 | 3.658 | 2044 |
| 65536 | 1 | all-write | auto | 25605 | 1677955192 | 42.322 | 1916 |

### x86-64: page-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.868 | 1768 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.209 | 1768 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 79.987 | 9700 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 2.442 | 2024 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 82.257 | 9700 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 71.126 | 9584 |

### ARM64: adaptive-codegen.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 40.081 | 1432 |
| 256 | - | generated | cow | - | - | 49.068 | 1432 |
| 256 | - | generated | adaptive | - | - | 36.784 | 1432 |
| 256 | - | generated | auto | - | - | 42.092 | 1432 |

### ARM64: array-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.61 | 1420 |
| 256 | 1 | read | cow | 38402 | 1434120 | 1.387 | 1412 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.476 | 1412 |
| 256 | 1 | read | page | 25604 | 6656584 | 1.542 | 1420 |
| 256 | 1 | read | auto | 25604 | 6656584 | 1.598 | 1420 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.649 | 1420 |
| 256 | 1 | one-write | cow | 64002 | 8090120 | 1.911 | 1420 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.544 | 1420 |
| 256 | 1 | one-write | page | 25604 | 6656584 | 1.64 | 1420 |
| 256 | 1 | one-write | auto | 25604 | 6656584 | 1.723 | 1412 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.637 | 1420 |
| 256 | 1 | all-write | cow | 64002 | 8090120 | 1.871 | 1420 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.592 | 1420 |
| 256 | 1 | all-write | page | 25604 | 6656584 | 1.618 | 1420 |
| 256 | 1 | all-write | auto | 25604 | 6656584 | 1.702 | 1420 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 145.991 | 9612 |
| 65536 | 64 | read | cow | 25802 | 959880 | 1.659 | 1548 |
| 65536 | 64 | read | adaptive | 131 | 135224 | 1.431 | 1548 |
| 65536 | 64 | read | page | 25764 | 4186664 | 2.917 | 1804 |
| 65536 | 64 | read | auto | 131 | 135224 | 1.754 | 1548 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 145.081 | 9612 |
| 65536 | 64 | one-write | cow | 26202 | 27175880 | 2.193 | 1676 |
| 65536 | 64 | one-write | adaptive | 531 | 26351224 | 1.892 | 1676 |
| 65536 | 64 | one-write | page | 25964 | 5007464 | 2.893 | 1804 |
| 65536 | 64 | one-write | auto | 531 | 26351224 | 2.267 | 1676 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 145.645 | 9612 |
| 65536 | 64 | all-write | cow | 64002 | 1679388680 | 73.879 | 9612 |
| 65536 | 64 | all-write | adaptive | 63999 | 1679388536 | 74.426 | 9612 |
| 65536 | 64 | all-write | page | 38564 | 56717864 | 4.9 | 2044 |
| 65536 | 64 | all-write | auto | 44929 | 108367784 | 7.054 | 2180 |
| 65536 | 64 | dense | stock | 51202 | 1678774280 | 150.581 | 9612 |
| 65536 | 64 | dense | cow | 64002 | 1679388680 | 79.477 | 9612 |
| 65536 | 64 | dense | adaptive | 63999 | 1679388536 | 80.303 | 9612 |
| 65536 | 64 | dense | page | 435364 | 1685185064 | 85.787 | 9868 |
| 65536 | 64 | dense | auto | 63999 | 1679388536 | 83.198 | 9612 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 29.883 | 1676 |
| 65536 | 1 | read | cow | 38402 | 1564680 | 1.804 | 1548 |
| 65536 | 1 | read | adaptive | 5 | 131192 | 1.632 | 1548 |
| 65536 | 1 | read | page | 25638 | 4182632 | 2.595 | 1804 |
| 65536 | 1 | read | auto | 5 | 131192 | 2.034 | 1548 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 29.842 | 1676 |
| 65536 | 1 | one-write | cow | 64002 | 1679388680 | 30.784 | 1676 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955192 | 29.945 | 1676 |
| 65536 | 1 | one-write | page | 38438 | 56713832 | 3.974 | 1804 |
| 65536 | 1 | one-write | auto | 25605 | 1677955192 | 30.443 | 1676 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 29.866 | 1676 |
| 65536 | 1 | all-write | cow | 64002 | 1679388680 | 30.846 | 1676 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955192 | 29.928 | 1676 |
| 65536 | 1 | all-write | page | 38438 | 56713832 | 3.962 | 1804 |
| 65536 | 1 | all-write | auto | 25605 | 1677955192 | 30.359 | 1668 |

### ARM64: page-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.978 | 1516 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.274 | 1516 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 64.068 | 9452 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 2.351 | 1768 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 65.975 | 9440 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 65.66 | 9328 |

Tracking overhead remains a negative control, particularly small arrays. Auto remains opt-in. No downstream or deployment changes.
