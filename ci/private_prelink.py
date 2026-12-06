"""Concurrent native external prelink must never share the dispatcher file."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

tree=Path(sys.argv[1]).resolve()
env=dict(os.environ, ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree),
         ICKLIBDIR=str(tree), ICKSYSDIR=str(tree/"pit/lib"), CC="/usr/bin/gcc")

def run(n):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/"program.i").write_text(f"DO .1 <- #{n}\nPLEASE READ OUT .1\nDO GIVE UP\nDO GIVE UP\n")
        meta=subprocess.run([str(tree/"ick"),"--syntax-metadata-private","program.i"],
                            cwd=tmp,env=env,capture_output=True,check=True,timeout=15)
        assert json.loads(meta.stdout)["version"]==1
        result=subprocess.run([str(tree/"ick"),"-b","-e","-Y","program.i"],
                              cwd=tmp,env=env,capture_output=True,check=True,timeout=15)
        assert b"/tmp/ickectmp.c" not in result.stderr,result.stderr
        assert not list(p.glob("ickectmp*")),list(p.iterdir())
        result=subprocess.run([str(p/"program"),"+wimpmode"],cwd=tmp,
                              capture_output=True,check=True,timeout=5)
        assert result.stdout==f"{n}\n".encode(),result
with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(run,range(1,9)))
print("concurrent private prelink passed")
