"""Run correctness-checked, Linux-only process benchmarks."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time

from ick_source import source

ROOT = Path(__file__).resolve().parents[1]
SMOKE = dict(startup=1, arithmetic=100, arrays=100, stash=20,
             alias=100, dispatch=2, sieve=256)
FULL = dict(startup=1, arithmetic=20000, arrays=20000, stash=5000,
            alias=20000, dispatch=20, sieve=65536)

def expected(case, n):
    if case == "startup":
        return b""
    if case == "sieve":
        # Independent trial-division oracle, not the benchmark algorithm.
        return "".join(f"{p}\n" for p in range(2, n)
                       if all(p % d for d in range(2, math.isqrt(p)+1))).encode()
    value = dict(arithmetic=3*n, arrays=n*(n+1)//2, stash=7*n,
                 alias=n, dispatch=42*n)[case] & 65535
    return (f"{value}\n" + ("0\n0\n" if case == "dispatch" else "")).encode()

def run(cmd, cwd, timeout, measure):
    # Small native parent avoids inheriting the benchmark runner's RSS floor.
    metrics = cwd / "metrics.json"
    metrics.unlink(missing_ok=True)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen([str(measure), str(metrics), *cmd], cwd=cwd,
                                stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except BaseException:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise
        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(), err.read()
        if proc.returncode:
            raise RuntimeError(f"{cmd}: {proc.returncode}: {stderr.decode(errors='replace')}")
        return stdout, json.loads(metrics.read_text())

def compile_command(cmd, cwd):
    start = time.perf_counter_ns()
    result = subprocess.run(cmd, cwd=cwd, timeout=60,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f"compile {cmd}: {result.stderr.decode(errors='replace')}")
    return time.perf_counter_ns() - start
