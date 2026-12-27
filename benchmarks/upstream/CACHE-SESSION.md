# Experimental reusable compiler session (Linux/GCC)

Optional Python research API, not a service or compiler default. Use a private
persistent root on a local filesystem and a trusted compiler build. One session
owns the root exclusively. One to four workers have stable private slots;
at most one additional waiting request per worker is admitted. Excess requests
or expired queue waits raise SessionBusy.

```python
from pathlib import Path
from cache_session import CompilerSession

with CompilerSession("/path/to/candidate", "/private/cache-root", workers=2) as session:
    result = session.compile(Path("program.i").read_bytes())
    Path("program").write_bytes(result["executable"])
    Path("program").chmod(0o700)
    print(result["stages"])
```

Import using PYTHONPATH=benchmarks/upstream. Join all caller threads before
closing. The API returns immutable executable bytes and compiler diagnostics;
it never runs supplied programs. Every build relinks. Set reuse=False to
bypass both caches. Diagnostics use the fixed workspace name program.i.

Frontend reuse requires the explicit compiler receipt and clean successful
compilation/linking. It admits only closed native programs with deterministic
callbacks where required; -b disables random bug injection. Unsupported
programs compile normally without frontend reuse. Missing C is failure even
if the old frontend exits zero. The API removes the receipt from stdout.

Keys cover exact source bytes, fixed recipe and compiler/library fingerprints.
Backend keys cover fresh exact preprocessed C, flags and toolchain identity.
SQLite transactions, digests and a shared 64-entry / 64 MiB payload cap cover
both artifact types, excluding database metadata and journal overhead.
Dependency stamps track toolchain files, symlinks, search-directory metadata
and frontend inputs. Validate before reuse, publication and return. Changes
fail closed and require reopening for a full content fingerprint. Scope:
trusted toolchain not mutated during a request; not hostile same-user/root
writers, arbitrary plugins, network filesystems or an atomic OS snapshot.
Fresh preprocessing and linking retain header/link-time dependency effects.

Benchmarks rotate 20 cold, exact-repeat warm and unique edited-source requests.
All output is checked against independent oracles. Session setup is separate;
stage timings cover queueing, dependency validation, frontend lookup/generation,
preprocessing, object lookup/build/restore/publication and linking. Timing is
not a correctness gate.

New objects wait for a successful link. A session reads the executable and
validates dependencies before publishing eligible misses together in one
SQLite transaction. Validation runs again before commit and after publication.
A failed insert rolls back the batch, including clock and eviction changes.
The compiled result remains usable on a recoverable SQLite write error.
Lookup touches and removal of corrupt rows remain independent transactions.
The quota still applies to individual rows. Session timing reports the
combined transaction under `cache_publish_ms`.
