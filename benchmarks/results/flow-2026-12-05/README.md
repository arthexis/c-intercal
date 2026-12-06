# Guarded control-flow optimization

The -N admission pass now records a closed user graph even when no
arithmetic library is needed. Existing semantic exclusions remain.
After codecheck and the existing optimizer passes, resolved NEXT
targets are analyzed before expression trees are freed by codegen.

Four local patterns:
1. NEXT -> FORGET #1: peak +1 frame, net zero, direct successor jump.
2. NEXT -> RESUME #1: peak +1 frame, net zero, direct continuation.
3. NEXT -> NEXT -> RESUME 1/2, with FORGET #1 at the inner return:
   peak +2, net zero; direct successor or original caller continuation.
   Condition must be a literal or a scalar proven not overloaded.
   Other values retain the original runtime evaluation and dispatch.
4. A bounded straight-line leaf starting with GETS and ending in
   RESUME #1: specialize only the return, not the body or push.
   Guard the actual top-of-stack return address, preserving alternate
   callers, entry paths and errors.

This is local peak-depth inference, not global stack analysis.
The original labels, switch cases and stock fallbacks remain.
Trace, insufficient stack capacity, or unproven return identity
prevent direct edges. COME FROM, abstention, backtracking, external
calls and other unsupported constructs are excluded. Complex aliases
remain excluded, and bound branch conditions retain original behavior.
Stack depth 80 is valid; an additional push must report ICL123I.
RESUME zero and underflow preserve ICL621I and ICL632I respectively.
No change to arbitrary FORGET/RESUME semantics or runtime stack ABI.

## Paired measurements

Run benchmarks/upstream/flow_bench.py --tree CANDIDATE --case CASE
--output REPORT. The same -b -OfN generated C is compiled with and
without -DICK_DISABLE_NATIVE_FLOW, identical -O2 and runtime library.
Three alternating samples; independent output checks. 500k iterations
for all loop cases; sieve below 65536 (6542 primes). Leaf workload
adds a real assignment subroutine call to each control iteration.
No performance CI threshold.

Local ARM64 Cortex-A72 shared host. CPU median ms:

| Workload | Disabled | Enabled |
|---|---:|---:|
| Control | 25.023 | 13.096 |
| Leaf | 40.312 | 17.593 |
| Arithmetic | 34.455 | 20.703 |
| Alias | 109.190 | 96.621 |
| Array STASH | 205.683 | 189.447 |
| Sieve | 37.603 | 27.986 |

Local compiler source 95bb644, with subsequent test-only commit
8897108. Reports retain actual compiler hash and repository revision.
All 18 differential fixtures pass: original -Of, -OfN, and forced
flow fallback, comparing stdout, stderr and exit status. Includes
depth boundaries, alternate leaf callers, invalid RESUME, bound
conditions, abstention, COME FROM, and 5040 backtracking lines.
Full upstream fuzz/distcheck and general semantic proof remain
outside scope. No deployment or downstream dependency change.

## Native cross-architecture CI

Both architectures passed at PR head 88971081848a7fdd2a89b785acbb5c9018323d78. [CI run](https://github.com/arthexis/c-intercal/actions/runs/47603755443). Paired median CPU ms, three samples per mode.

| Architecture | Workload | Flow disabled | Flow enabled | Speedup |
|---|---|---:|---:|---:|
| x86-64 | control | 5.218 | 2.485 | 2.10x |
| x86-64 | leaf | 7.822 | 3.352 | 2.33x |
| x86-64 | arithmetic | 6.237 | 3.640 | 1.71x |
| x86-64 | alias | 18.078 | 15.911 | 1.14x |
| x86-64 | stash | 30.866 | 27.879 | 1.11x |
| x86-64 | sieve | 11.048 | 8.763 | 1.26x |
| ARM64 | control | 5.692 | 2.826 | 2.01x |
| ARM64 | leaf | 8.237 | 4.043 | 2.04x |
| ARM64 | arithmetic | 7.307 | 4.580 | 1.60x |
| ARM64 | alias | 25.242 | 22.556 | 1.12x |
| ARM64 | stash | 40.183 | 37.453 | 1.07x |
| ARM64 | sieve | 8.600 | 6.846 | 1.26x |

All 18 new fixtures pass in stock, optimized and forced-fallback modes on both architectures. Full existing upstream pit, arithmetic, alias, STASH and bitwise tests also passed.
