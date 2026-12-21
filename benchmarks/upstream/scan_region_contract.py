"""Check opt-in scan-region lowering against the ordinary native path."""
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


def fixtures():
    n = 256
    lines = source("sieve", n).replace("PLEASE DO ", "DO ").splitlines()
    # Never rely on the initial contents of an INTERCAL array.
    lines[1:1] = [f"DO ,1 SUB #{i} <- #0" for i in range(1, n)]
    yield "sieve", lines, expected("sieve", n), True, True, None
    scan = max(i for i,t in enumerate(lines) if t=="DO .11 <- #2")
    # Independent masked array scan, deliberately not a prime workload.
    data = [f"DO ,1 <- #{n-1}"] + [
        f"DO ,1 SUB #{i} <- #{int(i%5 not in (2,4))}" for i in range(1,n)]
    pred = "".join(f"{i}\n" for i in range(2,n) if i%5 in (2,4)).encode()
    tail = lines[scan:]
    yield "masked-array", data+tail, pred, True, True, None
    state = tail.copy()
    state.insert(-1,"DO READ OUT .1 + .2 + .3 + .4 + .5 + .6 + .11 + .14 + .30")
    yield "exit-state", data+state, None, True, True, None
    output = [l.replace("DO READ OUT .11","DO READ OUT .11 + .14") for l in tail]
    yield "different-output", data+output, None, False, False, None
    beyond = [l.replace("DO .2 <- #255","DO .2 <- #256") for l in tail]
    yield "out-of-range", data+beyond, None, True, False, b"ICL241I"
    zero = tail.copy()
    zero[0] = "DO .11 <- #0"
    yield "zero-index", data+zero, None, True, False, b"ICL241I"
    odd = tail.copy()
    odd[0] = "DO .11 <- #3"
    k = odd.index("DO (1000) NEXT")
    odd[k-1:k+1] = ["DO .2 <- #2", "DO (1009) NEXT"]
    pred = "".join(f"{i}\n" for i in range(3,n,2) if i%5 in (2,4)).encode()
    yield "stride-two", data+odd, pred, True, True, None


def capture(d, tree, text, enable, disable=False):
    env=dict(os.environ, ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree),
             ICKLIBDIR=str(tree), ICKSYSDIR=str(tree/"pit/lib"))
    for name in ["ICK_EXPERIMENTAL_SCAN_LOOP","ICK_EXPERIMENTAL_FRONTEND_RECEIPT"]:
        env.pop(name,None)
    if enable:
        env["ICK_EXPERIMENTAL_SCAN_LOOP"]="1"
        env["ICK_EXPERIMENTAL_FRONTEND_RECEIPT"]="1"
    (d/"p.i").write_text(text)
    p=subprocess.run([str(tree/"ick"),"-b","-OfN","-c","p.i"],cwd=d,env=env,
                     check=True,capture_output=True,timeout=30)
    if enable:
        assert b"ICK_FRONTEND_CACHE_V1" not in p.stdout
    c=(d/"p.c").read_text()
    marker="if (clear) { const ick_type16 *data=a->data.tail;"
    assert c.count(marker)==c.count("/* proved flat array scan */")
    probe='if (clear) { const ick_type16 *data=a->data.tail; fputs("scan-region-entered\\n",stderr);'
    (d/"p.c").write_text(c.replace(marker,probe))
    flags=["-DICK_DISABLE_NATIVE_FLOW"] if disable else []
    compile_command(["gcc","-O3",f"-I{tree}",*flags,"p.c",str(tree/"libick.a"),"-o","p"],d)
    p=subprocess.run([str(d/"p"),"+wimpmode"],cwd=d,capture_output=True,timeout=15)
    diagnostics=re.findall(rb"(?:ICL\d+I|ON THE WAY TO )[^\n]+",p.stderr)
    return (c.count("/* proved flat array scan */"), (p.returncode,p.stdout,diagnostics),
            b"scan-region-entered\n" in p.stderr)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tree",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    tree=a.tree.resolve()
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-scan-region-") as tmp:
        d=Path(tmp)
        for name,lines,oracle,admit,fast,error in fixtures():
            text=polite(lines)
            off= capture(d,tree,text,False)
            on= capture(d,tree,text,True)
            fallback=capture(d,tree,text,True,disable=True)
            assert off[0]==0 and on[0]==int(admit),(name,off[0],on[0])
            assert off[1]==on[1]==fallback[1],(name,off[1],on[1],fallback[1])
            assert not off[2] and on[2]==fast and not fallback[2],(name,off[2],on[2],fallback[2])
            if oracle is not None:
                assert on[1][:2]==(0,oracle),(name,on[1])
            if error:
                assert on[1][0] and any(x.startswith(error) for x in on[1][2]),(name,on[1])
            rows.append(dict(case=name,region=admit,observed_fast_path=on[2],exit=on[1][0]))
    a.output.write_text(json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    main()
