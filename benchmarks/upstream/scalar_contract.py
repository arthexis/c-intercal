"""Run with TREE [rounds]. Last hit bit is the freshly linked driver's object."""
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from persistent_cache import PersistentCache
from scalar_regions import build


def program(n):
    lines = [".65535 <- #%d" % n]
    lines += [f".{i} <- .{i-1 if i > 1 else 65535}" for i in range(1, 94)]
    lines += ["READ OUT .93", "GIVE UP"]
    return "".join(("PLEASE " if i % 4 == 1 else "") + "DO " + s + "\n"
                   for i, s in enumerate(lines)).encode()


def main(tree, rounds):
    env = dict(os.environ, ICKINCLUDEDIR=str(tree), ICKCSKELDIR=str(tree),
               ICKSYSDIR=str(tree/"pit/lib"), ICKLIBDIR=str(tree), CC="gcc")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        cache = PersistentCache(d/"cache")
        exe = d/"program"
        samples = {k: [] for k in ("native", "clean", "edited", "warm")}

        def check(mode, src, expected):
            start = time.perf_counter()
            if mode == "native":
                (d/"program.i").write_bytes(src)
                exe.unlink(missing_ok=True)
                subprocess.run([tree/"ick", "-b", "program.i"], cwd=d, env=env,
                               timeout=30, check=True)
            else:
                binary, hits = build(tree, src, cache, reuse=mode != "clean")
                assert hits == expected, (mode, hits)
                exe.write_bytes(binary)
                exe.chmod(0o700)
            samples[mode].append(1000*(time.perf_counter()-start))
            q = subprocess.run([exe, "+wimpmode"], capture_output=True, check=True, timeout=5)
            assert (b"WIMP MODE" in q.stderr if mode == "native" else not q.stderr)
            return q.stdout

        try:
            for i in range(rounds):
                src = program(65535-i)
                modes = ["native", "clean", "edited"]
                modes = modes[i % 3:] + modes[:i % 3]
                for mode in modes + ["warm"]:
                    hits = [False]*4
                    if mode == "warm":
                        hits = [True]*4
                    elif mode == "edited" and i:
                        hits = [False, True, True, True]
                    assert check(mode, src, hits) == f"{65535-i}\n".encode()
            for mode, times in samples.items():
                print(mode, statistics.median(times), sorted(times)[math.ceil(.95*rounds)-1], max(times))
            for bad in (b"DO NOT .1 <- #1", b"DO :1 <- #1", b"DO WRITE IN .1",
                        b"DO .1 <- #1$#2", b"DO %50 .1 <- #1"):
                try:
                    build(tree, bad+b"\nPLEASE DO .2 <- #2\nDO READ OUT .2\nDO GIVE UP\n", cache)
                except subprocess.CalledProcessError as exc:
                    assert not exc.stdout and b"unsupported" in exc.stderr
                else:
                    raise AssertionError(bad)
        finally:
            cache.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), int(sys.argv[2]) if len(sys.argv)>2 else 2)
