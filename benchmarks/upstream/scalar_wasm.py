"""Direct binary encoder for trusted ick-scalar-v1. No C or linker stage."""
import tempfile
from pathlib import Path

from scalar_regions import parse


def leb(n, signed=False):
    if n < 0:
        raise ValueError(n)
    data = bytearray()
    while n >= (64 if signed else 128):
        data.append(128 | (n & 127))
        n >>= 7
    data.append(n)
    return bytes(data)


def block(data):
    return leb(len(data)) + data


def compile_wasm(tree, source):
    with tempfile.TemporaryDirectory() as tmp:
        rows = list(parse(tree, Path(tmp), source))
    slots = {}
    code = bytearray()
    for line, op, dst, src in rows:
        if op == "stop":
            code.append(0x0b)  # end
            continue
        if op in ("set", "print"):
            code += b"\x41" + leb(src, signed=True)  # i32.const
        elif op in ("copy", "out"):
            code += b"\x20" + leb(slots.setdefault(src, len(slots)))  # local.get
        else:
            raise ValueError((line, op))
        if op in ("set", "copy"):
            code += b"\x21" + leb(slots.setdefault(dst, len(slots)))  # local.set
        else:
            code += b"\x10\x00"  # call env.out
    locals_ = b"\x01" + leb(len(slots)) + b"\x7f" if slots else b"\x00"
    sections = [
        (1, bytes.fromhex("02 60 01 7f 00 60 00 00")),  # (i32)->(), ()->()
        (2, b"\x01" + block(b"env") + block(b"out") + b"\x00\x00"),
        (3, b"\x01\x01"),
        (7, b"\x01" + block(b"run") + b"\x00\x01"),
        (10, b"\x01" + block(locals_ + code)),
    ]
    return b"\0asm\x01\0\0\0" + b"".join(bytes([i])+block(s) for i, s in sections)
