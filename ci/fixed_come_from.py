"""Native fixed reverse-transfer contract. No timing thresholds in CI."""
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

tree = Path(sys.argv[1]).resolve()
fixture = Path(__file__).with_suffix(".i").read_text()
environment = {
    **os.environ, "ICKINCLUDEDIR": str(tree), "ICKCSKELDIR": str(tree),
    "ICKLIBDIR": str(tree), "ICKSYSDIR": str(tree / "pit" / "lib"),
}


def compile_case(work, name, text, enabled, link=True, cflags=()):
    source = work / f"{name}.i"
    source.write_text(text)
    env = dict(environment)
    env.pop("ICK_EXP1", None)
    if enabled:
        env["ICK_EXP1"] = "1"
    subprocess.run([tree / "ick", "-b", "-OfN", "-c", source.name],
                   cwd=work, env=env, check=True, timeout=20)
    c = source.with_suffix(".c")
    exe = work / name
    if link:
        build_c(c, exe, cflags)
    return exe, c.read_text()


def build_c(c, exe, cflags=()):
    subprocess.run(["gcc", "-O2", "-I" + str(tree), *cflags, c,
                    tree / "libick.a", "-o", exe], check=True, timeout=30)


def run(exe, wimp=True):
    result = subprocess.run([exe, *(["+wimpmode"] if wimp else [])],
                            capture_output=True, timeout=15)
    return result.returncode, result.stdout, result.stderr.replace(
        str(exe).encode(), b"PROGRAM")


def check_errors(work, name, source, code, status):
    original, _ = compile_case(work, name + "-off", source, False)
    optimized, _ = compile_case(work, name + "-on", source, True)
    details = run(original)
    assert details == run(optimized), name
    assert details[0] == status and code in details[2], (name, details)


def check_unconditional(work, expected):
    # Same sieve and selector. Remove the toggle, use the ordinary exit,
    # and let the successful selector reach its fixed COME FROM directly.
    source = fixture.replace("PLEASE ", "")
    body, handler = source.split("(20024) DO FORGET #1\n")
    assert handler == "DO ABSTAIN FROM (20026)\nDO (20022) NEXT\nDO GIVE UP\n"
    body = body.replace("DO REINSTATE (20026)\n", "")
    body = body.replace("DO (20024) NEXT\n", "DO (20005) NEXT\n")
    body = body.replace("(20022) DO FORGET #1\nDO (20005) NEXT\n",
                        "(20022) DO FORGET #1\n")
    assert "ABSTAIN" not in body and "REINSTATE" not in body
    source = "\n".join(line.replace("DO ", "PLEASE DO ", 1) if i % 4 == 0 else line
                       for i, line in enumerate(body.splitlines())) + "\n"
    fallback, plain = compile_case(work, "unconditional-off", source, False)
    native, optimized = compile_case(work, "unconditional-on", source, True)
    forced, _ = compile_case(work, "unconditional-forced", source, True,
                             cflags=("-DICK_DISABLE_NATIVE_FLOW",
                                     "-DICK_DISABLE_INDUCTION"))
    assert "guarded native flow" not in plain
    assert "guarded native flow" in optimized
    assert "proved overflow induction bounds" in optimized
    assert re.search(r"/\* line \d+ is a suck point[^\n]*\n\s*\{\s*goto C\d+;",
                     optimized)
    for exe in (fallback, native, forced):
        assert run(exe)[:2] == (0, expected)
        assert run(exe, False) == run(fallback, False)


def main():
    with tempfile.TemporaryDirectory(prefix="ick-fixed-reverse-") as tmp:
        work = Path(tmp)
        expected = "".join(f"{x}\n" for x in range(2, 65536)
                           if all(x % i for i in range(2, math.isqrt(x) + 1))).encode()
        check_unconditional(work, expected)
        stock, plain = compile_case(work, "fallback", fixture, False)
        fast, optimized = compile_case(work, "native", fixture, True)
        forced, _ = compile_case(work, "force-flow-fallback", fixture, True,
                                cflags=("-DICK_DISABLE_NATIVE_FLOW",
                                        "-DICK_DISABLE_INDUCTION",
                                        "-DICK_DISABLE_SCALAR_DATAFLOW",
                                        "-DICK_DISABLE_UNIQUE_ARRAY"))
        assert "guarded native flow" not in plain
        assert "guarded native flow" in optimized
        # The native edge must reach the same runtime guard, after FORGET.
        label = re.search(r"ick_popnext\(0x1\);\n\s*\}\n(NF\d+):;\n"
                          r"\s*/\*[^\n]*suck point[^\n]*\n\s*if \(!ICKABSTAINED", optimized)
        assert label and optimized.count(f"goto {label[1]};") >= 2
        for exe in (stock, fast, forced):
            assert run(exe)[:2] == (0, expected)
            assert run(exe, False) == run(stock, False)
        # Verify both guard outcomes against marking counts, not just output.
        guard = (r"(    /\* line \d+ is a suck point[^\n]+\n"
                 r"    if \(!ICKABSTAINED\(\d+\)\) \{\n)(\tgoto C\d+;\n    \})")
        for name, generated in (("off", plain), ("on", optimized)):
            assert len(re.findall(guard, generated)) == 1
            text = re.sub(guard, r'\g<1>    fputs("T", stderr);\n\g<2> else fputs("F", stderr);',
                          generated)
            src = work / f"trace-{name}.c"
            src.write_text(text)
            exe = src.with_suffix("")
            build_c(src, exe)
            status, actual, err = run(exe, False)
            assert (status, actual) == run(stock, False)[:2]
            assert len(err) == 123950 and err.count(b"T") == 123896 and err.count(b"F") == 54
        negative = {
            "computed": fixture.replace("COME FROM (20022)", "COME FROM #20022"),
            "other-abstain": fixture.replace("ABSTAIN FROM (20026)", "ABSTAIN FROM (20022)"),
            "other-reinstate": fixture.replace("REINSTATE (20026)", "REINSTATE (20022)"),
            "wrong-pop": re.sub(r"(\(20022\) (?:PLEASE )?DO FORGET )#1", r"\g<1>#2", fixture),
        }
        for name, text in negative.items():
            assert text != fixture
            _, c = compile_case(work, name, text, True, link=False)
            assert "guarded native flow" not in c and "guarded native syslib" not in c, name
        check_errors(work, "bounds", fixture.replace("DO ,1 <- #65535", "DO ,1 <- #127"),
                     b"ICL241I", 241)
        check_errors(work, "overflow", fixture.replace("DO .11 <- #2\nDO (20002) NEXT",
                                                      "DO .11 <- #257\nDO (20002) NEXT"),
                     b"DOUBLE OR SINGLE PRECISION OVERFLOW", 0)
        depth = 80
        prefix = ["DO (30001) NEXT", "DO GIVE UP"] + [
            f"({30000 + i}) DO ({30001 + i}) NEXT" for i in range(1, depth)]
        prefix.append(f"({30000 + depth}) DO .31 <- #0")
        text = "\n".join(line.replace("DO ", "PLEASE DO ", 1) if i % 4 == 0 else line
                         for i, line in enumerate(prefix))
        check_errors(work, "full-next-stack", text + "\n" + fixture, b"ICL123I", 123)
    print("fixed COME FROM: unguarded and ABSTAIN paths, prime oracle, fallback and diagnostics passed")


if __name__ == "__main__":
    main()
