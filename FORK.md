# C-INTERCAL optimization research

Upstream: https://gitlab.com/esr/intercal, identified in the maintainer's
README at https://www.catb.org/~esr/intercal/README.html.
Pristine 0.30 tag: 1f1710d5417a9e1419141bed7e6f0662190ee4d2.
Debian original 0.30 archive SHA-256:
b38b62a61a3cb5b0d3ce9f2d09c97bd74796979d532615073025a7fff6be1715.
The entire src directory matches the Git tag. The archive additionally
contains generated build/parser files absent from the Git checkout.
This is a GitLab-derived independent repository, not a GitHub network
fork. No claim that 0.30 is the latest release.

Upstream COPYING, copyright notices, skeleton exceptions and manual
license terms are preserved. New compiler changes and standalone
benchmark/CI code are offered under GPL-2.0-or-later. No proprietary
integration code or credentials are included. Main initially preserves
the tag; optimization/0.30 is the review branch.

Four separate commits implement the bounded scalar stashbox cache,
binary SELECT, guarded -N arithmetic and eleven-entry expansion.
Arithmetic is opt-in (-b -OfN). Runtime improvements apply without
-N; the nonbinary SELECT path is unchanged. No downstream pin changes.

## Verification

Use ci/build.sh /tmp/ick-verification, then ci/regress.sh on stock and
candidate trees with -b and on candidate with '-b -OfN'.
Use ci/contracts.sh STOCK CANDIDATE RESULTS and benchmarks/compare.py
--stock STOCK --candidate CANDIDATE --case sieve --output report.json.
The original 0.30 pit Makefile has malformed prerequisites and its
regresscheck signals failure via text, not exit status. The runner
supplies executable prerequisites to original test recipes, checks
FAILED output and separately runs icat. This is the upstream pit
suite, not additional upstream fuzz or distcheck targets.

## Initial ARM64 evidence

Cortex-A72, three repetitions, full output oracle. Stock and candidate
runtime libraries compiled from source. The remote job limit interrupted
OIL compilation; both local builds reused identical previously built
OIL optimizer objects. CI builds from scratch. CPU medians in ms:

| Workload | C | CPython | Stock | Runtime | Runtime + -N |
|---|---:|---:|---:|---:|---:|
| 500k arithmetic | 5.297 | 241.256 | 1025.659 | 743.045 | 35.545 |
| Sieve <65536 | 5.702 | 154.334 | 213.459 | 151.597 | 36.177 |

All 6542 primes verified. Actual-runtime stash contract and 2,971,040
SELECT comparisons against stock passed. The full local pit regression
attempt timed out at the remote 60-second limit; CI runs it on both
architectures. No universal conformance or resource-failure claim.

### Syntax metadata API

\`ick --syntax-metadata program.i\` writes one JSON object to stdout, version 1:
\`definitions\`, \`next\`, \`other_targets\`, \`onespots\`, \`twospots\` are sorted,
unique numeric arrays. The parser and implicit system libraries are used;
targets are reported before semantic rewriting, including unresolved NEXT.
Comments/literals are not calls. No C is generated, no linker is run and
no program is executed. Only one binary-base .i input is accepted; normal
compiler flags and behavior are unchanged. This is discovery, not full
semantic validation: consumers must still compile the original program.

### Native admission diagnostics

Set `ICK_EXPLAIN_NATIVE=1` with `-b -OfN` to print the user-code boundary
decision to stderr. A final, unconditional RESUME closes that boundary
without a synthetic GIVE UP: it transfers control or reports the same stack
error as before. A potentially skipped final RESUME, overloaded terminal
operand, or possible fall-through does not satisfy this proof. The canonical
syslib check and all per-edge runtime guards still apply. The focused
`benchmarks/upstream/terminal_resume_contract.py` check compares the original
backend, native backend and forced control-flow fallback.

### Experimental flat array scan

Compile with `ICK_EXPERIMENTAL_SCAN_LOOP=1 ick -b -OfN` to try a closed,
positive-stride scan that conditionally reads out numeric indices from
a small rank-one array. The compiler checks the balanced scan graph.
The generated code checks bounds, layout, stride alignment and runtime
observability before the first fast-path iteration. The final two
iterations stay on the ordinary path to materialize exit state.
This experiment is off by default and does not issue a frontend cache
receipt. The scan-region differential checks exercise independent masks,
stride two, exit registers, out-of-bounds diagnostics and forced fallback.

### Experimental strided marking

With the native path enabled, set ICK_EXPERIMENTAL_MARK_LOOP=1 to
lower an admitted flat, rank-one 16-bit strided store loop. It preserves
the normal 1-based bounds check and copy-on-write detach at the first
store, rejects strides or shapes that could wrap or fail mid-loop, and
leaves the final iteration to the ordinary path. This experiment is
independent of ICK_EXPERIMENTAL_SCAN_LOOP and defaults off. Use
benchmarks/upstream/mark_region_bench.py for the startup-free ablation
against C with identical layout, output checksum and workload.
