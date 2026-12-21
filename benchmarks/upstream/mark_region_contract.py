"""Differential and runtime-entry tests for the opt-in flat marking region."""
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


def fill(start=3, stride=5, size=255, snapshot=False, variable=False):
    observed = [i for i in (1, 3, 4, 8, 13, 253, 254, 255) if i <= size]
    lines = [f"DO ,1 <- #{size}"] + [f"DO ,1 SUB #{i} <- #0" for i in observed]
    if snapshot:
        lines += ["DO STASH ,1"]
    lines += [f"DO .12 <- #{start}", f"DO .13 <- #{stride}"]
    if variable:
        lines += ["DO .15 <- #7"]
    assignment = "DO ,1 SUB .12 <- " + (".15" if variable else "#7")
    lines += ["DO (20004) NEXT","(20004) DO FORGET #1",assignment,
              "DO .1 <- .12","DO .2 <- .13","DO (1009) NEXT","DO .12 <- .3",
              "DO .14 <- .12~#65280",
              """DO .30 <- '?"'.14~.14'~#1"$#1'~#3""",
              "DO (20013) NEXT","DO (20005) NEXT",
              "(20013) DO (20014) NEXT","DO FORGET #1","DO (20004) NEXT",
              "(20014) DO RESUME .30","(20005) DO FORGET #1"]
    lines += [f"DO READ OUT ,1 SUB #{i}" for i in observed]
    lines += ["DO READ OUT .1 + .2 + .3 + .4 + .5 + .6 + .12 + .13 + .14 + .30"]
    if snapshot:
        lines += ["DO RETRIEVE ,1"] + [f"DO READ OUT ,1 SUB #{i}" for i in observed]
    lines += ["DO GIVE UP"]
    return lines, observed


def capture(tree, d, lines, enable, disabled=False, scan=False, shared_line=False):
    p=d/"p.i"; text=polite(lines)
    if shared_line:
        text,count=re.subn(r"(DO ,1 SUB \.12 <- #7)\n", r"\1 ", text)
        assert count==1
    p.write_text(text)
    env=dict(os.environ, ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree),
             ICKLIBDIR=str(tree), ICKSYSDIR=str(tree/"pit/lib"))
    for k in ["ICK_EXPERIMENTAL_MARK_LOOP","ICK_EXPERIMENTAL_SCAN_LOOP",
              "ICK_EXPERIMENTAL_FRONTEND_RECEIPT"]:
        env.pop(k,None)
    if scan: env["ICK_EXPERIMENTAL_SCAN_LOOP"]="1"
    if enable:
        env["ICK_EXPERIMENTAL_MARK_LOOP"]="1"
        env["ICK_EXPERIMENTAL_FRONTEND_RECEIPT"]="1"
    p=subprocess.run([str(tree/"ick"),"-b","-OfN","-c","p.i"],cwd=d,
                     env=env,check=True,capture_output=True,timeout=30)
    if enable:
        assert b"ICK_FRONTEND_CACHE_V1" not in p.stdout
    c=(d/"p.c").read_text()
    marker="if (clear) { ick_type16 *data;"
    sites=c.count("/* proved flat array marking */")
    assert c.count(marker)==sites
    if shared_line and sites:
        # Compare the accelerated accessor's diagnostic line to the existing
        # statement emitter on packed source, not to a source line plus one.
        original = re.search(
            r'/\* (?:PLEASE )?DO ,1 SUB \.12 <- #7.*?\*/.*?ick_lineno = (\d+);',
            c, re.S)
        optimized = re.search(r'ick_lineno=(\d+); \(void\)ick_aref1_small', c)
        assert original and optimized and original[1]==optimized[1]
    (d/"p.c").write_text(c.replace(marker,marker+' fputs("mark-region-entered\\n",stderr);'))
    flags=["-DICK_DISABLE_NATIVE_FLOW"] if disabled else []
    compile_command(["gcc","-O3",f"-I{tree}",*flags,"p.c",str(tree/"libick.a"),"-o","p"],d)
    p=subprocess.run([str(d/"p"),"+wimpmode"],cwd=d,capture_output=True,timeout=15)
    diagnostics=re.findall(rb"(?:ICL\d+I|ON THE WAY TO )[^\n]+",p.stderr)
    return sites,(p.returncode,p.stdout,diagnostics),b"mark-region-entered\n" in p.stderr


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tree",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    tree=a.tree.resolve()
    cases=[
        ("unaligned-stride", {}, True, True, None),
        ("snapshot", {"snapshot":True}, True, True, None),
        ("shared-source-line", {}, True, True, None),
        ("variable-store-rejected", {"variable":True}, False, False, None),
        ("single-iteration", {"start":254,"stride":2}, True, False, None),
        ("zero-index", {"start":0}, True, False, b"ICL241I"),
        ("short-shape", {"size":4}, True, False, b"ICL241I"),
        ("wrapping-stride", {"stride":65535}, True, False, b"ICL241I"),
    ]
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-mark-region-") as td:
        d=Path(td)
        for name,kw,admit,entered,error in cases:
            lines,observed=fill(**kw)
            shared = name=="shared-source-line"
            off=capture(tree,d,lines,False,shared_line=shared)
            on=capture(tree,d,lines,True,shared_line=shared)
            fallback=capture(tree,d,lines,True,disabled=True,shared_line=shared)
            assert not off[0] and bool(on[0])==admit,(name,off[0],on[0])
            assert off[1]==on[1]==fallback[1],(name,off[1],on[1],fallback[1])
            assert not off[2] and on[2]==entered and not fallback[2],(name,off[2],on[2],fallback[2])
            rc,stdout,diag=on[1]
            if error:
                assert rc and any(x.startswith(error) for x in diag),(name,on[1])
            else:
                start=kw.get("start",3); stride=kw.get("stride",5)
                want=[7 if i in range(start,256,stride) else 0 for i in observed]
                values=list(map(int,stdout.split()))
                assert not rc and values[:len(want)]==want,(name,values,want)
                if kw.get("snapshot"):
                    assert values[-len(want):]==[0]*len(want),(name,values)
            rows.append(dict(case=name,region=admit,observed_fast_path=entered,exit=rc))
        n=256
        lines=source("sieve",n).replace("PLEASE DO ","DO ").splitlines()
        lines[1:1]=[f"DO ,1 SUB #{i} <- #0" for i in range(1,n)]
        off=capture(tree,d,lines,False)
        both=capture(tree,d,lines,True,scan=True)
        assert off[1]==both[1]==(0,expected("sieve",n),[]) and both[0] and both[2]
        rows.append(dict(case="combined-sieve",region=True,observed_fast_path=True,exit=0))
    a.output.write_text(json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    main()
