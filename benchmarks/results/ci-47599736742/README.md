# Native cross-architecture verification

Source PR head: 129d4d1206e38c24d4a7f46e5eb00269e4e2d72d.
Tested PR merge tree: cac50d4e9dab4f024c9181178a8444db5a0f2e53.
CI: https://github.com/arthexis/c-intercal/actions/runs/47599736742.

Both Ubuntu 24.04 native architectures passed pristine, candidate default and candidate -OfN upstream pit regression recipes, differential contracts and full benchmarks. Each benchmark uses three samples and an independent output oracle. Arithmetic, stash and alias: 500,000 iterations; sieve: all 6,542 primes below 65,536. CPU medians in milliseconds. No performance gates. Compare within each architecture, not across different hosted runner hardware.

| Architecture | Workload | C | CPython | Pristine | Runtime only | Runtime + -N | Stock/native | Python/native |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| x86-64 | arithmetic | 1.454 | 35.491 | 138.392 | 115.974 | 4.569 | 30.29x | 7.77x |
| x86-64 | stash | 12.528 | 97.216 | 165.345 | 135.850 | 20.883 | 7.92x | 4.66x |
| x86-64 | alias | 1.459 | 39.502 | 526.522 | 347.065 | 354.869 | 1.48x | 0.11x |
| x86-64 | sieve | 0.843 | 20.786 | 35.792 | 30.452 | 8.883 | 4.03x | 2.34x |
| ARM64 | arithmetic | 1.801 | 61.350 | 205.343 | 149.825 | 7.368 | 27.87x | 8.33x |
| ARM64 | stash | 8.183 | 179.464 | 244.601 | 191.046 | 40.256 | 6.08x | 4.46x |
| ARM64 | alias | 1.792 | 65.711 | 663.951 | 552.688 | 552.670 | 1.20x | 0.12x |
| ARM64 | sieve | 1.103 | 35.149 | 45.162 | 33.784 | 8.717 | 5.18x | 4.03x |

Alias workloads are intentionally not admitted to native arithmetic (zero native sites); their improvement is from the runtime changes. The retained candidate regression log is the last (-OfN) invocation; default-mode logs remain in the linked CI job. The original pit checks are not the separate upstream fuzz or distcheck targets.

Raw JSON, including every timing sample, and regression logs were downloaded from the successful PR run. The documentation commit does not modify compiler or runtime source.
