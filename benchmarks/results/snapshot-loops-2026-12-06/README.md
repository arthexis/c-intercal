# Balanced snapshots and bounded index invariants

Base 7361ca2491f06ed789ded00a61fdeb23a9b7e49d includes the separately
merged syntax metadata API. Candidate ddf75a19dc3ffb5f450160c716cfe8c4f3acb458.
The existing closed-program -N admission is retained.

Up to 32 static single-entry regions, each exactly STASH / GETS /
RETRIEVE for the same single variable, qualify. No alternate entry
to the latter two statements, no intervening transfer or observable
operation other than assignment, and no other stash/retrieve sites
for that variable anywhere in the full graph. Scalar local saves
retain their original width. Array assignment must affect exactly
one literal rank-one subscript; capture one original element and
pointer if the live descriptor has valid rank, bounds and contiguous
backing. Otherwise run the original STASH, checked access and
RETRIEVE. No resize, sharing or reentry during the admitted region.
No heap allocation needed for the local save. OOM timing equivalence
is not claimed. Non-admitted nesting, unmatched retrieve, IGNORE,
rebinding, reverse expressions and backtracking remain on original
paths. No new ABI.

Checked unique array access can be inlined with GCC; other compilers
retain the runtime function. For a fixed rank-one snapshot-free array
initialized in a straight-line prefix before any control transfer,
and a user index initialized there with only positive literal
assignments anywhere in the program, the maximum literal proves
bounds for later access sites. Unknown shape, resize after entry,
input/retrieval, nonliteral/zero assignment, syslib registers or
overloading reject the proof. This is a finite literal-range invariant
across loops, not general arithmetic induction or CFG SSA.

Controls: ICK_DISABLE_LOCAL_SNAPSHOT restores the exact original
checked accessor and snapshot runtime, ICK_DISABLE_INLINE_ARRAY
restores out-of-line unique access, ICK_DISABLE_LOOP_BOUNDS restores
bounds checks. Existing adaptive and page tests force the local
snapshot path off to keep testing actual runtime storage transitions.
New contracts compare -Of, -OfN, and -OfN with these three options
disabled; 13 fixtures include width, invalid index, nesting,
underflow, alternate entry, IGNORE, rebinding, bounded index and
resize. Native CI retains all prior upstream and differential suites.

## Local ARM64 Cortex-A72
500,000 iterations, same generated C and runtime library. Three
alternating CPU/RSS samples, separately instrumented allocation
counts and requested bytes; independent checksums. Earlier exploratory
fallback used a more general accessor; final rerun restores exact
previous accessor. Corrected data in paired-final.json.

| Case | Disabled CPU ms | Enabled CPU ms | Alloc calls disabled/enabled | Requested bytes disabled/enabled |
|---|---:|---:|---:|---:|
| Array snapshot | 175.614 | 18.325 | 1000011 / 9 | 260000987 / 923 |
| Scalar snapshot | 27.035 | 12.003 | 6 / 5 | 418 / 378 |
| Bounded index | 25.263 | 16.128 | 9 / 9 | 449 / 449 |

Peak RSS median 1172 KiB in all six cases. Shared-host measurements,
no timing gates. Arrays cumulative benchmark uses general arithmetic
indices and does not qualify for the new literal range proof.
No deployment or Intercaller changes.

## Corrected native CI

Both jobs passed at ddf75a19dc3ffb5f450160c716cfe8c4f3acb458. [CI](https://github.com/arthexis/c-intercal/actions/runs/47645769520). CPU medians in ms.

| Arch | Case | C | Python | Pristine | Disabled | Native | Incremental | Cumulative |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| x86-64 | arithmetic | 1.433 | 36.294 | 136.709 | 1.603 | 1.656 | 0.97x | 82.55x |
| x86-64 | control | 0.602 | 27.339 | 94.196 | 1.500 | 1.522 | 0.99x | 61.89x |
| x86-64 | alias | 1.490 | 40.138 | 512.314 | 4.583 | 4.655 | 0.98x | 110.06x |
| x86-64 | arrays | 1.460 | 70.043 | 195.445 | 2.742 | 2.684 | 1.02x | 72.82x |
| x86-64 | stash | 12.892 | 95.825 | 152.587 | 15.722 | 2.149 | 7.32x | 71.00x |
| x86-64 | sieve | 0.851 | 21.433 | 35.967 | 6.741 | 6.763 | 1.00x | 5.32x |
| ARM64 | arithmetic | 1.616 | 42.096 | 171.524 | 2.068 | 2.111 | 0.98x | 81.25x |
| ARM64 | control | 1.280 | 33.060 | 115.458 | 1.312 | 1.334 | 0.98x | 86.55x |
| ARM64 | alias | 1.633 | 46.866 | 534.692 | 5.411 | 5.436 | 1.00x | 98.36x |
| ARM64 | arrays | 1.801 | 85.988 | 237.647 | 3.506 | 3.761 | 0.93x | 63.19x |
| ARM64 | stash | 6.465 | 123.940 | 199.490 | 22.855 | 3.094 | 7.39x | 64.48x |
| ARM64 | sieve | 0.694 | 22.200 | 36.696 | 3.904 | 3.949 | 0.99x | 9.29x |

| Arch | Case | Mode | CPU ms | Alloc calls | Requested bytes | RSS KiB |
|---|---|---|---:|---:|---:|---:|
| x86-64 | stash | disabled | 15.567 | 1000011 | 260000987 | 1688 |
| x86-64 | stash | enabled | 2.084 | 9 | 923 | 1816 |
| x86-64 | scalar-stash | disabled | 3.530 | 6 | 418 | 1816 |
| x86-64 | scalar-stash | enabled | 1.630 | 5 | 378 | 1816 |
| x86-64 | bounded-index | disabled | 3.625 | 9 | 449 | 1816 |
| x86-64 | bounded-index | enabled | 2.530 | 9 | 449 | 1816 |
| ARM64 | stash | disabled | 22.796 | 1000011 | 260000987 | 1424 |
| ARM64 | stash | enabled | 3.052 | 9 | 923 | 1432 |
| ARM64 | scalar-stash | disabled | 4.854 | 6 | 418 | 1424 |
| ARM64 | scalar-stash | enabled | 2.194 | 5 | 378 | 1432 |
| ARM64 | bounded-index | disabled | 4.510 | 9 | 449 | 1368 |
| ARM64 | bounded-index | enabled | 3.300 | 9 | 449 | 1432 |

All existing upstream and differential tests passed, including original COW runtime controls. Non-target timing variation/regressions retained. No deployment.
