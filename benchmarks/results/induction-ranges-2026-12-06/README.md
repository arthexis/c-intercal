# Induction ranges and balanced NEXT stack proofs

Base: 925e8e0f140ff096464bb717243b556a58673812 (PR #13).
Implementation: 75248f2bd317c75d493ada2e76e87dff49f00999.
Extra contract revision: e2c9a63101693cb0bf254e35ebb49e412e1725ef; no compiler changes.

The closed reachable graph proof admits only ordinary user statements,
canonical syslib calls, recognized balanced NEXT/FORGET or NEXT/RESUME
edges, and two-way helper branches with a proved 2-!scalar condition.
A reachable unsupported edge rejects the entire shallow proof; graph
size is bounded to 4096 statements. Original tracing, checked overflow,
mutable ignore and alias fallbacks remain. No depth reduction is assumed
for unproved programs. Actual helpers are still emitted.

Induction recognition requires a single-entry countdown loop, positive
literal initialization of the counter, exactly one decrement by one,
and one positive affine increment of a separate promoted onespot.
A canonical four-statement arithmetic update is recognized; alternate
entries, other mutations, zero count, overflow, unsupported loop bodies
or nonliteral initialization reject the proof. Range facts distinguish
sites before and after the update. Supported affine subscript expressions
use conservative interval arithmetic, with no intermediate wrap.
Fixed-shape snapshot-free access replaces repeated rank/dimension loads
with a literal bound; zero and out-of-range indices still diagnose.
Dead-store removal is limited to immediately overwritten pure scalar
transfers with no alternate entry to the second statement. No general
SSA, interprocedural analysis or arbitrary-loop proof is claimed.

ICK_DISABLE_INDUCTION restores depth guards, two-way tests, arithmetic
range checks, original accessors and overwritten scalar stores in the
same generated C. Other optimization switches remain independent.
compare.py rotates three samples and checks every output against its
independent oracle. Sieve checks all 6542 primes below 65536. CPU medians
include startup. Local ARM64 is a shared Cortex-A72 host. Gprof sampling
at 10 ms was too coarse for reliable sieve CPU attribution; raw call
counts and the larger array profile are retained.

Local ARM64 matched general array access 20.430 -> 12.674 ms; sieve
20.635 -> 19.263 ms. Native builds provide cross-architecture evidence.
Ten initial contracts plus two additional negative cases passed locally;
forced legacy NEXT execution also matches the selected induction fixtures.
No allocation-failure timing equivalence claim. No deployment or downstream
Intercaller changes.

## Native implementation CI

Both architecture jobs passed at 75248f2bd317c75d493ada2e76e87dff49f00999. [CI](https://github.com/arthexis/c-intercal/actions/runs/47647479996). CPU medians in ms, including startup.

| Arch | Case | C | Python | Pristine | Disabled | Native | Incremental | Cumulative |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| x86-64 | arithmetic | 1.575 | 50.859 | 177.744 | 2.082 | 1.748 | 1.19x | 101.68x |
| x86-64 | control | 0.747 | 37.476 | 120.569 | 1.674 | 1.144 | 1.46x | 105.39x |
| x86-64 | alias | 1.538 | 53.959 | 687.062 | 6.652 | 6.665 | 1.00x | 103.09x |
| x86-64 | arrays | 1.551 | 94.770 | 253.511 | 3.933 | 2.730 | 1.44x | 92.86x |
| x86-64 | stash | 13.845 | 147.527 | 214.703 | 3.081 | 2.649 | 1.16x | 81.05x |
| x86-64 | sieve | 0.955 | 28.042 | 46.765 | 7.882 | 7.698 | 1.02x | 6.07x |
| ARM64 | arithmetic | 1.788 | 62.159 | 205.937 | 2.893 | 2.247 | 1.29x | 91.65x |
| ARM64 | control | 1.508 | 42.712 | 136.115 | 1.957 | 1.551 | 1.26x | 87.76x |
| ARM64 | alias | 1.798 | 64.963 | 662.328 | 7.680 | 7.698 | 1.00x | 86.04x |
| ARM64 | arrays | 1.950 | 123.796 | 279.868 | 5.041 | 3.063 | 1.65x | 91.37x |
| ARM64 | stash | 8.120 | 182.021 | 244.341 | 4.290 | 3.654 | 1.17x | 66.87x |
| ARM64 | sieve | 1.121 | 34.469 | 45.499 | 5.701 | 5.352 | 1.07x | 8.50x |

Alias negative control has no emitted induction sites; slight timing differences remain. Sieve improvements are modest; full prime-multiple range proof remains open. All prior upstream and differential tests passed.

Expanded 12-fixture contract stage passed on both architectures at e2c9a63 ([CI](https://github.com/arthexis/c-intercal/actions/runs/47647653894)). The implementation sources are identical to the fully green revision 75248f2. Captured CI stage status is recorded separately; raw expanded x86-64 report is retained.
