# Scalar data-flow and guarded alias optimization

Baseline 8dbea7fdab7ad236c137b4881223897a0e5dd676.
Candidate 8f8aa41e51787201c3437f4cabf1791eed5889a1.

The existing closed-program admission is retained. Up to 32 user
scalars outside reserved canonical syslib registers are promoted to
native C locals initialized once before the control-flow dispatcher.
All STASH/RETRIEVE and IGNORE/REMEMBER targets remain global.
Overloaded programs are excluded from promotion; direct flow
conditions use the same storage as ordinary expressions. Checked
assignments and input keep original errors. GCC can eliminate
redundant loads and stores; no independent SSA/dead-store pass or
physical-register allocation guarantee. Library registers remain
global even when a native arithmetic call falls back.

Scan all tuples, including appended canonical library, for IGNORE.
Only flags that cannot be set are omitted from native arithmetic
guards. Stack checks and mutable flag checks remain. Forward literal
facts are limited to single-entry straight-line statements; reset
at labels, alternate entries, calls and other effects. For checked
addition/multiplication, omit overflow test only when both literals
prove safety or one operand is zero (or at most one for multiply).
No general interprocedural range analysis.

For overloaded programs, retain a candidate getter identity and
same-width target from a SLAT site. A direct read requires live
getter equality and a globally unbound target. All other bindings
and setters use existing callbacks. Rebinding, restoration and
recursive alias chains retain fallback. Complex reverse expressions,
user IGNORE and backtracking retain original admission exclusions.
No ABI changes or allocation-failure timing equivalence claim.

ICK_DISABLE_SCALAR_DATAFLOW restores global storage, omitted guard
tests and dynamic getter calls in the same generated C. compare.py
rotates three CPU/wall/RSS samples for pristine -Of, fork -Of,
fork -OfN, C, CPython and matched dataflow-disabled controls.
All workloads checked against independent output oracles.
New dataflow_contract.py compares stock, enabled and disabled
execution for 16 fixtures, including original diagnostics and
5040 backtracking lines. Full upstream and existing contracts run
on both native CI architectures. No timing-based gate.

## Local Cortex-A72 incremental CPU time
| Workload | Disabled ms | Enabled ms |
|---|---:|---:|
| Arithmetic | 21.303 | 11.228 |
| Control | 12.561 | 7.338 |
| Alias | 42.945 | 36.753 |
| Arrays | 35.325 | 20.089 |
| Sieve | 24.472 | 22.812 |

Shared-host measurements; three samples each. Local combined
contract commands encountered the remote time cap; targeted
positive and negative fixtures completed separately. Native CI
runs the complete suite without that cap. No deployment or
Intercaller dependency changes.

## Native CI results

Both runners passed at 8f8aa41e51787201c3437f4cabf1791eed5889a1. [CI](https://github.com/arthexis/c-intercal/actions/runs/47644205586). CPU medians in ms, including startup.

| Architecture | Case | C | CPython | Pristine | Fork default | Dataflow disabled | Native | Incremental speedup | Cumulative speedup |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| x86-64 | arithmetic | 1.484 | 40.524 | 161.368 | 123.775 | 3.129 | 2.010 | 1.56x | 80.28x |
| x86-64 | control | 0.623 | 30.203 | 103.214 | 82.398 | 2.478 | 1.592 | 1.56x | 64.83x |
| x86-64 | alias | 1.494 | 42.725 | 675.769 | 391.416 | 6.295 | 5.273 | 1.19x | 128.16x |
| x86-64 | arrays | 1.525 | 76.856 | 220.348 | 183.492 | 6.338 | 3.458 | 1.83x | 63.72x |
| x86-64 | stash | 14.737 | 114.366 | 190.766 | 155.082 | 21.922 | 21.553 | 1.02x | 8.85x |
| x86-64 | sieve | 0.940 | 23.790 | 38.242 | 29.328 | 4.089 | 3.836 | 1.07x | 9.97x |
| ARM64 | arithmetic | 1.719 | 60.431 | 205.646 | 151.731 | 4.596 | 2.795 | 1.64x | 73.58x |
| ARM64 | control | 1.464 | 41.076 | 135.853 | 100.937 | 2.860 | 1.920 | 1.49x | 70.76x |
| ARM64 | alias | 1.728 | 64.519 | 662.615 | 554.236 | 8.738 | 7.695 | 1.14x | 86.11x |
| ARM64 | arrays | 1.896 | 123.984 | 279.760 | 214.930 | 7.759 | 4.977 | 1.56x | 56.21x |
| ARM64 | stash | 8.120 | 186.475 | 244.281 | 202.350 | 33.586 | 32.035 | 1.05x | 7.63x |
| ARM64 | sieve | 1.022 | 33.409 | 45.099 | 34.095 | 6.154 | 5.656 | 1.09x | 7.97x |

All upstream and differential suites passed. No downstream changes or deployment.
