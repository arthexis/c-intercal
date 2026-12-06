# Depth-aware and integrated experimental page snapshots

Source a108afc441f457be881cc0c92b889fc3c65e2462.
Previous adaptive baseline c0cffd849d2f.
Nested observation scans at most 32 prior active stashboxes. It is
a performance hint, not authoritative ownership state. The nested
detach score saturates at 8; at >=3 repeated nested mutation bypasses
metadata caches. Shallow policy and size threshold remain unchanged.
Same-backing retrieval decays nested score. The first depth-only
experiment did not correct the dense nested regression. Disabling
metadata pooling in the repeated nested detach case restored near
eager speed locally; no proven allocator microarchitectural cause.

## Experimental integrated page backing

Only existing closed non-overloaded -b -OfN admitted programs can
activate this option via -DICK_EXPERIMENTAL_PAGES in generated C.
ICK_DISABLE_ARRAY_COW takes precedence. No downstream ABI change.
Convert unique rank-one contiguous storage >=32768 bytes on STASH.
Private registry keyed by dimension allocation; each descriptor
owns a table of refcounted 4096-byte payload pages. Indexed access
detaches the addressed page only. The last page may be partial.
The compiler routes proven reads through the indexed accessor when
page mode is requested. Raw access and bulk I/O materialize current
owner, preserving saved page tables. Unsupported shapes remain
contiguous; failed conversion leaves backing intact. Page metadata
failure can fall back through materialization and whole-buffer COW.
Allocation-failure timing can differ from eager copying. No mode
switching midprogram or external pointer lifetime support. Page
mode is experimental, not automatically selected.

Direct contract checks both widths, partial and adjacent pages,
interleaved variables, nested/ignored retrieval, rank changes,
raw pointer and bulk input materialization. Generated fixtures
compare stock, adaptive, forced eager, page, and page+forced eager.
Includes binary output, invalid bounds, and excluded backtracking
and overload paths. Full prior suites run in native CI. No universal
conformance claim; no upstream fuzz/distcheck in this work.

## Local ARM64 evidence

Cortex-A72 shared host. All timing medians of three runs. Allocation
traffic separately measured by linker wraps. 12,800 snapshots
(200 rounds of 64), 65,536 16-bit elements, same runtime. Each
all-write snapshot changes one element, not every page. See raw
JSON for all samples, allocation counts and RSS.

| Workload | Eager ms | Forced COW ms | Adaptive ms | Page ms |
|---|---:|---:|---:|---:|
| Read-only | 1354.922 | 8.184 | 5.984 | 17.051 |
| One write per round | 1398.546 | 15.032 | 12.793 | 15.409 |
| One write per snapshot | 1107.698 | 1064.411 | 1127.545 | 34.104 |

All-write requested bytes 1678774280/1679388680/1679388536/56717864;
peak RSS KiB 9304/9304/9304/1660 respectively. Read-only page mode
costs more than whole-buffer sharing, so do not enable by default.
Local depth-only and depth+pool experiments retained separately.
No deployment, no Intercaller changes.

## Native CI evidence

Both architecture jobs passed at a108afc441f457be881cc0c92b889fc3c65e2462. https://github.com/arthexis/c-intercal/actions/runs/47606879614. 15 fixtures in five configurations; the additional proved-read fixture passed locally and is included in the subsequent test-only commit.

### x86-64: adaptive-codegen.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 26.385 | 1688 |
| 256 | - | generated | cow | - | - | 32.414 | 1688 |
| 256 | - | generated | adaptive | - | - | 23.71 | 1688 |

### x86-64: array-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.167 | 1788 |
| 256 | 1 | read | cow | 38402 | 1434120 | 0.989 | 1788 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.059 | 1788 |
| 256 | 1 | read | page | 25604 | 6656584 | 1.142 | 1788 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.215 | 1788 |
| 256 | 1 | one-write | cow | 64002 | 8090120 | 1.335 | 1788 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.112 | 1788 |
| 256 | 1 | one-write | page | 25604 | 6656584 | 1.206 | 1788 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.194 | 1788 |
| 256 | 1 | all-write | cow | 64002 | 8090120 | 1.316 | 1788 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.116 | 1788 |
| 256 | 1 | all-write | page | 25604 | 6656584 | 1.193 | 1788 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 139.061 | 9920 |
| 65536 | 64 | read | cow | 25802 | 959880 | 1.264 | 1916 |
| 65536 | 64 | read | adaptive | 131 | 135224 | 1.088 | 1916 |
| 65536 | 64 | read | page | 25764 | 4186664 | 2.088 | 2172 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 140.56 | 9920 |
| 65536 | 64 | one-write | cow | 26202 | 27175880 | 1.789 | 2044 |
| 65536 | 64 | one-write | adaptive | 531 | 26351224 | 1.664 | 2044 |
| 65536 | 64 | one-write | page | 25964 | 5007464 | 2.1 | 2172 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 140.551 | 9920 |
| 65536 | 64 | all-write | cow | 64002 | 1679388680 | 80.838 | 9920 |
| 65536 | 64 | all-write | adaptive | 63999 | 1679388536 | 80.379 | 9920 |
| 65536 | 64 | all-write | page | 38564 | 56717864 | 3.49 | 2428 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 33.745 | 2044 |
| 65536 | 1 | read | cow | 38402 | 1564680 | 1.358 | 1916 |
| 65536 | 1 | read | adaptive | 5 | 131192 | 1.258 | 1916 |
| 65536 | 1 | read | page | 25638 | 4182632 | 1.863 | 2172 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 34.035 | 2044 |
| 65536 | 1 | one-write | cow | 64002 | 1679388680 | 33.629 | 2044 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955192 | 34.189 | 2044 |
| 65536 | 1 | one-write | page | 38438 | 56713832 | 2.716 | 2172 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 34.112 | 2044 |
| 65536 | 1 | all-write | cow | 64002 | 1679388680 | 33.932 | 2044 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955192 | 33.705 | 2044 |
| 65536 | 1 | all-write | page | 38438 | 56713832 | 2.759 | 2172 |

### x86-64: page-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.767 | 1768 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.071 | 1768 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 64.619 | 9832 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 1.955 | 2024 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 66.203 | 9832 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 56.973 | 9720 |

### ARM64: adaptive-codegen.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | - | generated | eager | - | - | 39.011 | 1428 |
| 256 | - | generated | cow | - | - | 48.977 | 1428 |
| 256 | - | generated | adaptive | - | - | 34.469 | 1428 |

### ARM64: array-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 256 | 1 | read | stock | 51202 | 7475720 | 1.598 | 1412 |
| 256 | 1 | read | cow | 38402 | 1434120 | 1.357 | 1412 |
| 256 | 1 | read | adaptive | 25604 | 6656584 | 1.443 | 1412 |
| 256 | 1 | read | page | 25604 | 6656584 | 1.524 | 1412 |
| 256 | 1 | one-write | stock | 51202 | 7475720 | 1.638 | 1412 |
| 256 | 1 | one-write | cow | 64002 | 8090120 | 1.918 | 1412 |
| 256 | 1 | one-write | adaptive | 25604 | 6656584 | 1.508 | 1412 |
| 256 | 1 | one-write | page | 25604 | 6656584 | 1.632 | 1412 |
| 256 | 1 | all-write | stock | 51202 | 7475720 | 1.662 | 1412 |
| 256 | 1 | all-write | cow | 64002 | 8090120 | 1.904 | 1412 |
| 256 | 1 | all-write | adaptive | 25604 | 6656584 | 1.496 | 1412 |
| 256 | 1 | all-write | page | 25604 | 6656584 | 1.62 | 1412 |
| 65536 | 64 | read | stock | 51202 | 1678774280 | 152.963 | 9604 |
| 65536 | 64 | read | cow | 25802 | 959880 | 1.588 | 1540 |
| 65536 | 64 | read | adaptive | 131 | 135224 | 1.389 | 1540 |
| 65536 | 64 | read | page | 25764 | 4186664 | 2.825 | 1796 |
| 65536 | 64 | one-write | stock | 51202 | 1678774280 | 155.905 | 9604 |
| 65536 | 64 | one-write | cow | 26202 | 27175880 | 2.184 | 1668 |
| 65536 | 64 | one-write | adaptive | 531 | 26351224 | 1.953 | 1660 |
| 65536 | 64 | one-write | page | 25964 | 5007464 | 2.929 | 1792 |
| 65536 | 64 | all-write | stock | 51202 | 1678774280 | 152.174 | 9604 |
| 65536 | 64 | all-write | cow | 64002 | 1679388680 | 77.328 | 9604 |
| 65536 | 64 | all-write | adaptive | 63999 | 1679388536 | 75.133 | 9604 |
| 65536 | 64 | all-write | page | 38564 | 56717864 | 4.844 | 1924 |
| 65536 | 1 | read | stock | 51202 | 1678774280 | 29.754 | 1668 |
| 65536 | 1 | read | cow | 38402 | 1564680 | 1.741 | 1540 |
| 65536 | 1 | read | adaptive | 5 | 131192 | 1.572 | 1536 |
| 65536 | 1 | read | page | 25638 | 4182632 | 2.598 | 1796 |
| 65536 | 1 | one-write | stock | 51202 | 1678774280 | 29.885 | 1668 |
| 65536 | 1 | one-write | cow | 64002 | 1679388680 | 30.673 | 1668 |
| 65536 | 1 | one-write | adaptive | 25605 | 1677955192 | 29.782 | 1668 |
| 65536 | 1 | one-write | page | 38438 | 56713832 | 3.895 | 1796 |
| 65536 | 1 | all-write | stock | 51202 | 1678774280 | 29.854 | 1668 |
| 65536 | 1 | all-write | cow | 64002 | 1679388680 | 30.745 | 1668 |
| 65536 | 1 | all-write | adaptive | 25605 | 1677955192 | 29.746 | 1668 |
| 65536 | 1 | all-write | page | 38438 | 56713832 | 3.913 | 1796 |

### ARM64: page-bench.json

| Elements | Depth | Workload | Mode | Alloc calls | Requested bytes | CPU ms | RSS KiB |
|---|---|---|---|---:|---:|---:|---:|
| 65537 | 64 | read | whole | 6402 | 182286 | 0.963 | 1516 |
| 65537 | 64 | read | page | 6434 | 1821070 | 1.29 | 1516 |
| 65537 | 64 | sparse | whole | 12802 | 839081486 | 67.032 | 9452 |
| 65537 | 64 | sparse | page | 12834 | 28061070 | 2.39 | 1772 |
| 65537 | 64 | dense | whole | 12802 | 839081486 | 70.607 | 9452 |
| 65537 | 64 | dense | page | 211234 | 841501070 | 68.452 | 9324 |

No timing-based gates. Page mode remains opt-in; no downstream or deployment changes.
