"""Private Linux/GCC proof. Only consume IR from the trusted sibling ick."""
import subprocess
import tempfile
from pathlib import Path

from object_cache import digest

FLAGS = ["-nostdinc", "-O1", "-x", "c", "-c", "-"]


def parse(tree, directory, source):
    (directory / "program.i").write_bytes(source)
    result = subprocess.run([tree / "ick", "--scalar-ir-v1", "program.i"],
                            cwd=directory, env={"LC_ALL": "C"}, capture_output=True,
                            check=True, timeout=15)
    header, *rows = result.stdout.decode("ascii").splitlines()
    if header != "ick-scalar-v1" or result.stderr:
        raise ValueError(result.stderr or header)
    for row in rows:
        line, op, dst, src = row.split()
        yield int(line), op, int(dst), int(src)


def lower(rows, width):
    if width < 1:
        raise ValueError("region width")
    names = []
    for start in range(0, len(rows), width):
        name = "part%d" % start
        names.append(name)
        body = ["void %s(unsigned *v, void (*out)(unsigned)) {" % name]
        for _, op, dst, src in rows[start:start + width]:
            value = f"v[{src}]" if op in ("copy", "out") else str(src)
            if op in ("set", "copy"):
                body.append(f"v[{dst}] = {value};")
            elif op in ("print", "out"):
                body.append(f"out({value});")
            elif op != "stop":
                raise ValueError(op)
        yield "\n".join(body + ["}"]).encode()
    driver = ["extern int printf(const char *, ...);", "static unsigned v[65536];",
              'static void out(unsigned n) { printf("%u\\n", n); }']
    driver += [f"void {n}(unsigned *, void (*)(unsigned));" for n in names]
    driver += ["int main(void) {"] + [f"{n}(v, out);" for n in names]
    yield "\n".join(driver + ["return 0; }"]).encode()


def build(tree, source, cache, width=32, reuse=True):
    pending, hits, objects = [], [], []
    cache.check_current()
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        rows = list(parse(tree, d, source))
        for index, code in enumerate(lower(rows, width)):
            path = d / f"{index}.o"
            key = digest(repr(("scalar-v1", cache.identity, FLAGS, code)).encode())
            data = cache.lookup(key) if reuse else None
            hits.append(data is not None)
            if data is None:
                result = cache.call([*FLAGS, "-o", str(path)], d, code)
                if result.stderr or result.stdout:
                    raise ValueError(result.stderr or result.stdout)
                if reuse:
                    pending.append((key, path.read_bytes()))
            else:
                path.write_bytes(data)
            objects.append(str(path))
        result = cache.call([*objects, "-o", "program"], d)
        if result.stderr or result.stdout:
            raise ValueError(result.stderr or result.stdout)
        executable = (d / "program").read_bytes()
        cache.check_current()
        cache.publish_batch(pending, cache.check_current)
        cache.check_current()
        return executable, hits
