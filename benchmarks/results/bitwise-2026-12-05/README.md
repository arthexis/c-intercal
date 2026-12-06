# Binary operator optimization research

Source revision 158bdf484f05393e503d03b5daaad4db3ee90e57.
Previous runtime 77ecba8f55872fdb494920d87e347eb0b7fbda78.
SELECT low contiguous masks now return r & mask (zero and full width
included), otherwise the previous sparse set-bit walk remains.
ICK_ENABLE_DENSE_SELECT is an experimental GCC-compatible 32-bit
parallel prefix compressor, dispatched at population >=16, not default.
ICK_ENABLE_BMI2 builds isolated target("bmi2") functions on supported
GCC-compatible x86 targets. Runtime CPUID support is checked before
PEXT/PDEP. ICK_FORCE_PORTABLE suppresses the hardware path. No global
-mbmi2, no new baseline CPU requirement. All nonbinary code unchanged.

The existing -N eligibility pass permits constant contiguous SELECT
emission as a single shift/mask and literal MINGLE specialization with
a precomputed half and one checked dynamic operand. Existing optimizer
passes may already optimize many ordinary expressions; these changes
particularly help admitted programs with simple aliases. Evaluation is
not duplicated or omitted. The MINGLE helper is binary-only generated
code ABI; use the matched compiler/runtime headers and library. The
stock MINGLE IE533 diagnostic and original reverse paths are preserved.

## Methodology

Run ci/build.sh WORK, then ci/bitwise.sh WORK/stock WORK/candidate OUT.
Five variants: previous, portable, dense, bmi2 and forced. 4096 fixed
seed inputs, 256 passes (1,048,576 operations/sample), three CPU clock
samples. Densities 0,1,4,8,16,24,31,32, and -1 = fixed low 16-bit mask;
MINGLE uses random valid 16-bit operands and a separate constant-right
workload. Compare within architecture and workload, not between hosts.
Independent bit/digit oracles plus output checksums. Each configuration
passes 2,971,040 SELECT comparisons and 2,400,006 MINGLE comparisons
across bases 2..7, with additional checked literal helper calls in the
four candidate builds. Width error exit and stderr must match stock.
Compiler fixtures verify user-level constant emission, dynamic masks,
binding beneath zero SELECT, MINGLE width error beneath zero SELECT,
and both literal MINGLE sides. No timing-based CI thresholds.

Local ARM64: Cortex-A72, GCC -O2, shared host; BMI2 config is portable
on this architecture. Raw CSV and compiler contract retained. CPU
medians ns/call, final local run:

| Workload | Previous | Portable | Dense option |
|---|---:|---:|---:|
| SELECT 1 bit | 7.61 | 8.62 | 10.54 |
| SELECT 8 bits | 29.27 | 30.29 | 32.07 |
| SELECT 16 bits | 55.54 | 55.99 | 48.65 |
| SELECT 24 bits | 80.43 | 81.37 | 49.02 |
| SELECT 31 bits | 102.22 | 100.93 | 47.93 |
| SELECT 32 bits | 120.76 | 6.10 | 6.08 |
| SELECT low 16 | 54.50 | 6.06 | 6.06 |
| MINGLE random | 14.86 | 14.95 | 15.12 |
| MINGLE literal | 14.86 | 9.39 | 9.59 |

The dense path hurts sparse workloads. Keep both dense and BMI2
experimental pending architecture-specific performance review. The
portable shortcut has a small sparse-mask cost. No global conformance
or memory-exhaustion equivalence claim. No downstream pin or deployment.

## Native CI results

Both architectures passed full upstream pit regression, previous differential contracts, bitwise variants and complete benchmarks at 158bdf484f05393e503d03b5daaad4db3ee90e57. [CI run](https://github.com/arthexis/c-intercal/actions/runs/47602816620). CPU ns/call; -1 denotes low 16-bit mask.

| Architecture | Operator | Density | Previous | Portable | Dense | BMI2 option | Forced portable |
|---|---|---:|---:|---:|---:|---:|---:|
| x86-64 | select | 0 | 1.03 | 1.05 | 1.14 | 1.14 | 1.05 |
| x86-64 | select | 1 | 1.57 | 1.90 | 2.94 | 1.13 | 1.89 |
| x86-64 | select | 4 | 2.90 | 3.21 | 4.17 | 1.14 | 3.18 |
| x86-64 | select | 8 | 5.17 | 4.97 | 6.10 | 1.16 | 4.99 |
| x86-64 | select | 16 | 10.22 | 10.34 | 13.79 | 1.15 | 10.38 |
| x86-64 | select | 24 | 16.23 | 16.33 | 13.88 | 1.14 | 16.57 |
| x86-64 | select | 31 | 22.02 | 21.34 | 13.60 | 1.13 | 21.38 |
| x86-64 | select | 32 | 22.87 | 1.04 | 1.12 | 1.14 | 1.06 |
| x86-64 | select | -1 | 10.17 | 1.04 | 1.13 | 1.15 | 1.04 |
| x86-64 | mingle | 16 | 2.56 | 2.55 | 2.55 | 1.17 | 2.56 |
| x86-64 | mingle-constant | 16 | 2.55 | 1.62 | 1.62 | 1.42 | 1.62 |
| ARM64 | select | 0 | 1.19 | 1.18 | 1.19 | 1.19 | 1.18 |
| ARM64 | select | 1 | 1.48 | 1.77 | 2.22 | 1.76 | 1.77 |
| ARM64 | select | 4 | 3.36 | 3.52 | 3.80 | 3.53 | 3.52 |
| ARM64 | select | 8 | 6.99 | 7.13 | 7.20 | 7.13 | 7.12 |
| ARM64 | select | 16 | 15.01 | 15.22 | 9.70 | 15.24 | 15.24 |
| ARM64 | select | 24 | 23.40 | 23.60 | 9.71 | 23.61 | 23.62 |
| ARM64 | select | 31 | 30.83 | 30.01 | 9.50 | 30.01 | 30.00 |
| ARM64 | select | 32 | 31.84 | 1.18 | 1.18 | 1.18 | 1.18 |
| ARM64 | select | -1 | 15.01 | 1.18 | 1.18 | 1.18 | 1.18 |
| ARM64 | mingle | 16 | 3.27 | 3.26 | 3.26 | 3.26 | 3.26 |
| ARM64 | mingle-constant | 16 | 3.27 | 1.93 | 1.93 | 1.93 | 1.93 |

Actual BMI2 support confirmed on the x86-64 runner. ARM64 BMI2-option build uses portable fallback. Optional algorithms are not enabled by default. Full program benchmarks use the default runtime; optional variants are validated by direct operator contracts, not the full upstream suite.
