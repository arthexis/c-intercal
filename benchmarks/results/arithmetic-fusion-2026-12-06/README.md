# Experimental arithmetic fusion and overflow induction

Base ac945ae36d88b3d817859b53f339e370a86ff627 (PR #14).
Validated d479495e817885a6db7ca0be568aca2998456f70.
Independent draft PR #16; overlaps concurrent PR #15, which was left untouched.
Do not merge both without reconciliation.

The closed shallow non-overloaded graph admits four-statement blocks:
pure narrow setup of .1/.2, canonical NEXT, and transfer of .3 to a
promoted user scalar. Six labels (1000,1009,1010,1030,1039,1040).
Original register effects and flag writes are retained; checked overflow,
trace and mutable ignore guards fall back before any writes. No ABI change.
Positive initialization and checked self-increments establish a positive
factor. A checked square initializes the marking index, and a verified
nonoverflow flag backedge preserves positivity before each addition.
No inference of positivity after wrap; alternative entries, unknown
shapes and unsupported mutations reject the proof. Full-width array
bounds can be removed on the admitted marking access.
Both passes opt-in via ICK_EXPERIMENTAL_FUSION; ICK_DISABLE_FUSION restores
the prior path. No general relational solver or allocation-failure
timing equivalence claim.

Local shared Cortex-A72: arrays 12.056 -> 11.785 ms; sieve 21.173 ->
19.748 ms, three CPU samples. Local long contract batches exceeded
remote cap; hosted suites completed all 38 fixtures, including register
effects, checked errors, and negative controls.

## I/O control

READ OUT calls ick_pout, which flushes on every record. Ordinary C baseline
uses buffered printf. sieve_io_control.py compares the same 6542 prime
outputs with seven rotated CPU samples. Local medians:
C buffered 4.462 ms; C per-record flush 17.008 ms; existing INTERCAL
19.787 ms; experimental INTERCAL 19.083 ms. The latter is 1.12x slower
than flushed C, not 4.28x as with buffered C. This is not a pure compute
measurement. No output semantics changed.

## Native CI

Both runners passed all existing suites and 38 new fixtures.
https://github.com/arthexis/c-intercal/actions/runs/47649774497
Median CPU ms, three samples, output oracles unchanged.

| Arch | Workload | C | CPython | Pristine | Native | Fusion | Incremental | Cumulative |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| x86-64 | arithmetic | 1.420 | 39.160 | 161.690 | 1.639 | 1.474 | 1.11x | 109.69x |
| x86-64 | control | 0.589 | 32.593 | 104.437 | 1.157 | 1.021 | 1.13x | 102.29x |
| x86-64 | alias | 1.446 | 41.791 | 680.000 | 5.260 | 5.047 | 1.04x | 134.73x |
| x86-64 | arrays | 1.486 | 74.751 | 221.956 | 2.374 | 2.259 | 1.05x | 98.25x |
| x86-64 | stash | 13.899 | 106.973 | 190.211 | 2.474 | 2.378 | 1.04x | 79.99x |
| x86-64 | sieve | 0.877 | 23.773 | 38.806 | 3.624 | 3.364 | 1.08x | 11.54x |
| ARM64 | arithmetic | 1.755 | 60.443 | 205.124 | 2.238 | 2.086 | 1.07x | 98.33x |
| ARM64 | control | 1.469 | 43.663 | 136.000 | 1.541 | 1.326 | 1.16x | 102.56x |
| ARM64 | alias | 1.762 | 64.690 | 666.515 | 7.602 | 7.612 | 1.00x | 87.56x |
| ARM64 | arrays | 1.908 | 126.321 | 280.617 | 3.017 | 2.814 | 1.07x | 99.72x |
| ARM64 | stash | 8.061 | 177.854 | 245.135 | 3.666 | 3.647 | 1.01x | 67.22x |
| ARM64 | sieve | 1.055 | 34.669 | 45.760 | 5.376 | 5.266 | 1.02x | 8.69x |

No timing gates, deployment or Intercaller changes.
