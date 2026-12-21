"""Exercise native admission without an unreachable GIVE UP sentinel."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from compiler_contract import polite
from run import compile_command, expected
from ick_source import source


def scan():
    lines = ["DO ,1 <- #4",
             "DO ,1 SUB #1 <- #7", "DO ,1 SUB #2 <- #0",
             "DO ,1 SUB #3 <- #9", "DO ,1 SUB #4 <- #0",
             "DO .11 <- #1", "DO (21000) NEXT",
             "(21000) DO FORGET #1", "DO .12 <- ,1 SUB .11",
             """DO .30 <- '?"'.12~.12'~#1"$#1'~#3""",
             "DO (21001) NEXT", "DO (21006) NEXT",
             "(21006) DO FORGET #1", "DO READ OUT .12", "DO (21002) NEXT",
             "(21002) DO FORGET #1", "DO .1 <- .11", "DO .2 <- #1", "DO (1009) NEXT",
             "DO .11 <- .3",
             "DO .1 <- .11", "DO .2 <- #5", "DO (1010) NEXT",
             """DO .30 <- '?"'.3~.3'~#1"$#1'~#3""",
             "DO (21003) NEXT", "DO (21000) NEXT",
             "(21003) DO (21004) NEXT", "DO FORGET #1", "DO GIVE UP",
             "(21004) DO RESUME .30",
             "(21001) DO (21005) NEXT", "DO FORGET #1", "DO (21002) NEXT",
             "(21005) DO RESUME .30"]
    return lines


def sieve():
    lines = source("sieve", 256).replace("PLEASE DO ", "DO ").splitlines()
    helper = next(l for l in reversed(lines) if l.endswith("DO RESUME .30"))
    lines.remove(helper)
    return [*lines, helper]


def compile_fixture(tree, d, lines, flags, syslib, *, explain, compact=False):
    (d / "p.i").write_text(polite(lines))
    env = dict(os.environ, ICKSYSDIR=str(syslib),
               ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree), ICKLIBDIR=str(tree))
    env.pop("ICK_EXPLAIN_NATIVE", None)
    env.pop("ICK_EXPERIMENTAL_COMPACT_SYSLIB", None)
    if explain:
        env["ICK_EXPLAIN_NATIVE"] = "1"
    if compact:
        env["ICK_EXPERIMENTAL_COMPACT_SYSLIB"] = "1"
    p = subprocess.run([str(tree / "ick"), *flags, "-c", "p.i"], cwd=d,
                       env=env, check=True, capture_output=True, timeout=30)
    return (d / "p.c").read_text(), p.stderr.decode()


def run_fixture(tree, d, switches=()):
    compile_command(["gcc", "-O2", *switches, f"-I{tree}", "p.c",
                     str(tree / "libick.a"), "-o", "p"], d)
    p = subprocess.run([str(d / "p"), "+wimpmode"], cwd=d, capture_output=True, timeout=15)
    errors = re.findall(rb"ICL\d+I[^\n]*", p.stderr)
    location = re.findall(rb"ON THE WAY TO [^\n]+", p.stderr)
    return p.returncode, p.stdout, errors, location


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    tree = a.tree.resolve()
    syslib = tree / "pit/lib"
    fixtures = [
        ("scan", scan(), b"7\n9\n", "terminal RESUME", True, None),
        ("sieve", sieve(), expected("sieve", 256), "terminal RESUME", True, None),
        ("sentinel", [*scan(), "DO GIVE UP"], b"7\n9\n", "terminal GIVE UP", True, None),
        ("possible-fallthrough", [*scan(), "DO .14 <- #0"], b"7\n9\n",
         "may fall through", False, None),
        ("abstained-terminal", [*scan(), "DO NOT RESUME #1"], b"7\n9\n",
         None, False, None),
        ("probabilistic-terminal", [*scan(), "DO %50 RESUME #1"], b"7\n9\n",
         None, False, None),
        ("resume-zero", ["DO .1 <- #0", "DO .2 <- #0", "DO (1009) NEXT",
                         "DO RESUME .3"], None, "terminal RESUME", True, b"ICL621I"),
        ("resume-underflow", ["DO .1 <- #1", "DO .2 <- #0", "DO (1009) NEXT",
                              "DO RESUME .3"], None, "terminal RESUME", True, b"ICL632I"),
    ]
    rows = []
    with tempfile.TemporaryDirectory(prefix="ick-terminal-resume-") as tmp:
        d = Path(tmp)
        other = d / "other-syslib"
        other.mkdir()
        (other / "syslib.i").write_bytes((syslib / "syslib.i").read_bytes() + b"\n")
        fixtures.append(("noncanonical-library", scan(), b"7\n9\n",
                         "not byte-identical", False, None))
        for name, lines, output, note, eligible, error in fixtures:
            lib = other if name == "noncanonical-library" else syslib
            off, off_note = compile_fixture(tree, d, lines, ["-b", "-Of"], lib, explain=False)
            stock = run_fixture(tree, d)
            on, on_note = compile_fixture(tree, d, lines, ["-b", "-OfN"], lib, explain=True)
            optimized = run_fixture(tree, d)
            fallback = run_fixture(tree, d, ("-DICK_DISABLE_NATIVE_FLOW",
                                            "-DICK_DISABLE_INLINE_ARRAY"))
            assert not off_note and "guarded native syslib" not in off, name
            assert bool("guarded native syslib" in on) == eligible, (name, on_note)
            assert not note or note in on_note, (name, on_note)
            assert stock == optimized == fallback, (name, stock, optimized, fallback)
            if output is not None:
                assert optimized[:2] == (0, output), (name, optimized)
            if error:
                assert optimized[0] != 0 and any(e.startswith(error) for e in optimized[2]), (name, optimized)
            if name in ("scan", "sieve"):
                assert "proved binary branch" in on and "ick_aref(" not in on, name
                _, quiet_note = compile_fixture(tree, d, lines, ["-b", "-OfN"], lib,
                                                explain=False, compact=True)
                assert not quiet_note and run_fixture(tree, d) == stock, (name, quiet_note)
            rows.append(dict(case=name, native=eligible, diagnostic=on_note.strip()))
    a.output.write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
