# Private scalar IR v1 and regional object experiment

Run python3 benchmarks/upstream/scalar_contract.py TREE 21 with the candidate
tree from ci/build.sh. Linux/GCC only. Times are end-to-end build milliseconds
(median, nearest-rank p95, maximum) excluding execution and cache setup.
The first edited sample seeds a fresh cache. Warm follows each edit.
Compare numeric stdout and successful exit under +wimpmode. The standalone
proof omits the native runtime banner, Roman formatting and tracing.

The explicit ick --scalar-ir-v1 program.i mode uses the normal binary parser
and deterministic -b semantics. No backend is selected by default for this IR.
The header is ick-scalar-v1 followed by ordered records of line, opcode,
destination and operand. Ordinal identifies a statement within this build.
set and print take an unsigned 16-bit immediate, copy and out read a slot.
Slots use external onespot names 1..65535, initially zero. Output has
destination zero. Final stop has both fields zero. No branches, labels,
overloads, arrays, probabilistic execution, abstention or multi-item output.
Return to conventional compilation on unsupported input. Never use partial IR.

The optional Python harness reparses the entire source. Each fixed-width
group becomes one object with a start-ordinal symbol. An ordered driver
passes mutable state and a numeric output callback. Changes to values flow
through state at runtime. Line-only differences are irrelevant to this
untraced target. Keys include exact generated code, flags, ABI version and
PersistentCache identity. There are no header inputs (-nostdinc). Use the
same trusted immutable toolchain and private local root as CACHE-SESSION.md.
Always relink and validate before transactionally publishing misses.
Insertions may shift every following region. The prototype does not establish
general incremental performance or change the production ick pipeline.

## Direct WebAssembly proof

From benchmarks/upstream, call scalar_wasm.compile_wasm(tree, source)
with a Path to a trusted ick tree and source bytes. The native parser
runs as a subprocess. The encoder consumes only its validated v1 stream
and returns a Wasm 1 binary directly, without invoking a C compiler,
assembler, linker or runtime library. Unsupported input raises an error.
The caller may explicitly choose the conventional backend instead.

The sole import env.out takes one nonnegative i32 in 0..65535 and returns
nothing. Export run takes no arguments and returns nothing. Each call
starts with zero-initialized locals. A host can collect ordered numeric
events, including repeats. No memory, WASI, Roman text formatting, stdin,
tracing or random bug injection is provided. This is an interface probe,
not a browser compiler or a replacement for the C-to-Wasm reference.

Run python3 benchmarks/upstream/scalar_wasm_contract.py TREE with Node
and GCC installed. The test compares decimal output to native -b runs
and independent expected values. It also validates module bytes,
determinism, signed constant boundaries, large local indices and reset.

Before expanding the ABI, version typed expressions and source spans,
model dynamic control and reentry, define runtime errors and I/O, and
check both native and C-to-Wasm parity. Browser use still requires the
real frontend in-process, measured toolchain/cache reproducibility
and explicit downstream review. No Intercaller changes are required here.
