"""Reconstructed regression for external reverse-transfer guards."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

tree = Path(sys.argv[1]).resolve()
env = dict(os.environ, ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree),
           ICKLIBDIR=str(tree), ICKSYSDIR=str(tree/"pit/lib"), CC="/usr/bin/gcc")

def run(source, external, modules=()):
    with tempfile.TemporaryDirectory(prefix="reverse-contract-") as d:
        p=Path(d)
        (p/"program.i").write_text(source)
        for name,body in modules:
            (p/name).write_text(body)
        q=subprocess.run([str(tree/"ick"),"-b",*(["-e"] if external else []),
                          "program.i",*(n for n,_ in modules)],cwd=p,env=env,
                         capture_output=True,check=True,timeout=20)
        assert not q.stderr,q.stderr
        q=subprocess.run([str(p/"program"),"+wimpmode"],cwd=p,env=env,
                         capture_output=True,check=True,timeout=5)
        return q.stdout

for name,expected in (
    ("onceagain",b"1\n2\n3\n3\n4\n5\n6\n2\n3\n4\n6\n9\n8\n8\n"),
    ("testonce",None)):
    src=(tree/"pit/tests"/(name+".i")).read_text()
    closed=run(src,False)
    assert expected is None or closed==expected,(name,closed)
    external=run(src,True)
    assert external==closed,(name,closed,external)
    print(name,"PASS",flush=True)

# A side-effecting C target must be evaluated once per candidate search.
# The selected reverse transfer terminates via the existing NEXT stack.
src="DO (100) NEXT\nPLEASE DO READ OUT #3\nDO GIVE UP\n(100) DO READ OUT #1\nDO RESUME #1\n"
for macro in ("ick_comefrom","ick_comefromif","ick_nextfrom","ick_nextfromif"):
    predicate=",1" if macro.endswith("if") else ""
    # NEXT FROM returns to the suckpoint and COME FROM discards it;
    # both print the caller's final value after a single transfer.
    mod=f'''#include <stdio.h>
#include <ick_ec.h>
static unsigned long target(void) {{ puts("4"); return 100; }}
ICK_EC_FUNC_START(candidate)
{{
    {macro}(target(){predicate});
    puts("2");
    ick_resume(1);
}}
ICK_EC_FUNC_END
'''
    out=run(src,True,(("candidate.c",mod),))
    assert out==b"1\n4\n2\n3\n",(macro,out)
    print(macro,"PASS",flush=True)
