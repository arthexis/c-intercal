"""Validate the raw module and compare two invocations with native ick -b."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from scalar_wasm import compile_wasm

RUN = """
const bytes = require('fs').readFileSync(0);
if (!WebAssembly.validate(bytes)) throw Error('invalid wasm');
const mod = new WebAssembly.Module(bytes);
const instance = new WebAssembly.Instance(mod, {env:{out:n=>console.log(n)}});
instance.exports.run();
instance.exports.run();
"""


def encode(lines):
    return "".join(("PLEASE " if i % 4 == 1 else "") + "DO " + s + "\n"
                   for i, s in enumerate(lines)).encode()


def cases():
    for n in (0, 63, 64, 127, 128, 8191, 8192, 65535):
        yield [f"READ OUT #{n}", "READ OUT #0", "READ OUT #1", "GIVE UP"], [n, 0, 1]
    yield ["READ OUT .65535", ".65535 <- #42", ".1 <- .65535", ".65535 <- #8",
           "READ OUT .1", "READ OUT .65535", "READ OUT .1", "GIVE UP"], [0, 42, 8, 42]
    yield [f".{i} <- #{i}" for i in range(1, 131)] + ["READ OUT .130", "GIVE UP"], [130]


def main(tree):
    env = dict(os.environ, ICKINCLUDEDIR=str(tree), ICKCSKELDIR=str(tree),
               ICKSYSDIR=str(tree/"pit/lib"), ICKLIBDIR=str(tree), CC="gcc")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        for lines, values in cases():
            src = encode(lines)
            binary = compile_wasm(tree, src)
            assert binary == compile_wasm(tree, src)
            wasm = subprocess.run(["node", "-e", RUN], input=binary, cwd=d,
                                  capture_output=True, timeout=15, check=True)
            (d/"program.i").write_bytes(src)
            (d/"program").unlink(missing_ok=True)
            subprocess.run([tree/"ick", "-b", "program.i"], cwd=d, env=env,
                           timeout=30, check=True)
            native = subprocess.run([d/"program", "+wimpmode"], cwd=d,
                                    capture_output=True, timeout=5, check=True)
            assert native.stdout == "".join(f"{n}\n" for n in values).encode()
            assert wasm.stdout == native.stdout * 2 and not wasm.stderr
        for first in ("WRITE IN .1", ".1 <- #1$#2", "NOT READ OUT .1", "READ OUT .1 + .2"):
            try:
                compile_wasm(tree, encode([first, ".2 <- #3", "READ OUT .2", "GIVE UP"]))
            except subprocess.CalledProcessError as exc:
                assert not exc.stdout and b"unsupported" in exc.stderr
            else:
                raise AssertionError(first)
    print("direct scalar Wasm contract passed")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
