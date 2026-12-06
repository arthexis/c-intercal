# Conservative scalar alias optimization

The opt-in -b -OfN pass now accepts closed ordinary binary programs with
simple scalar SLAT expressions. Before automatic syslib inclusion it
walks user expressions, recording every possible scalar binding by
internal symbol index. A scalar that cannot be bound can use direct
storage reads and the existing checked ick_assign path. The stock
simple-alias callback itself uses these direct accesses when its target
is proven never bound. No unconditional flattening of dynamic alias chains.

The exact stock syslib identity requirement remains, and native arithmetic
tests both getter and setter identities of all eleven library registers
at runtime. Bound or restored nondefault accessors force the original
NEXT path. Stashbox metadata, recursive callback guards, SLAT side effects
and original reverse-assignment code remain intact. Complex expression
aliases, IGNORE, external code, choicepoints, weaving and multithreading
remain outside the admitted subset. The original -O/-f passes are still
disabled for overloading; they are not silently enabled. This is not
whole-language conformance proof or memory-exhaustion equivalence.

## Initial local ARM64 evidence

Cortex-A72 shared host, 500k alias increments, 16-bit checksum 41248,
three samples per variant, CPU time ms: C 4.663; CPython 231.534;
pristine INTERCAL 3663.429; previous runtime 2455.372; native 125.457.
The local JSON records the pre-commit base revision b1d63cd because
measurement preceded source commit 7445e60; the compiled candidate
hash is retained in the report. The source changes used for that build
match commit 7445e60.

Separate generated C inspection: 151 -> 1 indirect getter sites,
126 -> 2 indirect setter sites, 0 -> 3 guarded arithmetic sites.
Separate GCC -O2 -pg builds with the same runtime library generated
the flat gprof reports here. Stock SELECT accounts for 44.17% of
sampled self time, MINGLE 8.74%; candidate samples are much shorter
(0.15s versus 2.06s sampled total), hence coarse. Not timing samples.

To reproduce, build the compiler trees with ci/build.sh, generate the
alias workload with benchmarks/ick_source.py source('alias',20000,
batches=25), compile with candidate ick -b -Of -c and -b -OfN -c,
count literal .get( and .set( sites and link each generated C file
with gcc -O2 -pg, matching headers and libick.a. Run +wimpmode and
gprof -b -p executable gmon.out separately. Verify output equality.
For uninstrumented timing use benchmarks/compare.py --case alias.

The local contracts include rebinding, alias chains, a bound syslib
register and restored metadata, self recursion, ignored target,
reverse SELECT assignment, wide alias and 5040 backtracking output
lines with an actual alias. The CI contract asserts both admission
and output equivalence, with independent expectations for scalar cases.
No deployment or downstream pin changes.

## Native CI verification

Both runners passed all upstream regression and differential contracts at PR head b0d333e46e0836deed88fe203273d1ecbdbec166. CI run: https://github.com/arthexis/c-intercal/actions/runs/47601657583. Three samples per benchmark; CPU ms.

| Architecture | Workload | C | CPython | Stock | Runtime | Runtime + -N | Python/native |
|---|---|---:|---:|---:|---:|---:|---:|
| x86-64 | alias | 1.612 | 42.500 | 675.530 | 409.377 | 17.835 | 2.38x |
| x86-64 | arithmetic | 1.544 | 42.065 | 161.141 | 131.154 | 6.337 | 6.64x |
| x86-64 | stash | 14.951 | 108.728 | 190.581 | 152.864 | 26.606 | 4.09x |
| x86-64 | sieve | 0.993 | 24.488 | 38.289 | 29.412 | 6.376 | 3.84x |
| ARM64 | alias | 1.762 | 65.746 | 661.920 | 552.859 | 27.282 | 2.41x |
| ARM64 | arithmetic | 1.791 | 60.811 | 205.792 | 149.117 | 7.336 | 8.29x |
| ARM64 | stash | 8.034 | 179.885 | 244.392 | 191.149 | 40.225 | 4.47x |
| ARM64 | sieve | 1.025 | 33.741 | 45.281 | 33.544 | 8.579 | 3.93x |
