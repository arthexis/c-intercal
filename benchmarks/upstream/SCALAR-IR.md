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
