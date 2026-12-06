"""Canonical arithmetic block fusion and overflow-edge range contracts."""
import argparse,json,os,sys,tempfile,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ick_source import source
from run import expected
from compiler_contract import compile_run,deep_program,polite
def prog(lines):
    lines=lines+["DO GIVE UP"]
    return "\n".join(t.replace("DO ","PLEASE DO ",1) if i<len(lines)//3 else t for i,t in enumerate(lines))+"\n"
def block(label,a,b):
    return [
        f"DO .11 <- #{a}",f"DO .12 <- #{b}",
        "DO .4 <- #123","DO .5 <- #222","DO .6 <- #333",
        "DO .1 <- .11","DO .2 <- .12",f"DO ({label}) NEXT",
        "DO .13 <- .3",
        "DO READ OUT .1 + .2 + .3 + .4 + .5 + .6 + .11 + .12 + .13",
    ]

def full_register_fixture():
    rng=random.Random(422)
    lines=[];values=[];count=0
    for label in (1000,1009,1010,1030,1039):
        pairs=[(0,0),(0,65535),(1,65535),(255,255),(65535,65535)]
        pairs += [(rng.randrange(65536),rng.randrange(65536)) for _ in range(24)]
        for a,b in pairs:
            v=a-b if label==1010 else a*b if label in (1030,1039) else a+b
            if label in (1000,1030) and v>65535:
                continue
            lines.extend(block(label,a,b))
            flag=(2 if v>65535 else 1) if label in (1009,1039) else 123
            values.extend((a,b,v&65535,flag,222,333,a,b,v&65535))
            count+=1
    return polite(lines+["DO GIVE UP"]), "".join(f"{v}\n" for v in values).encode(),count

def relational_model():
    """Independent mathematical check of the sieve's overflow-controlled loop.
    This is not a compiler admission proof: it validates the candidate
    invariant for every permitted prime-factor candidate, including composites.
    """
    from math import isqrt
    rows=[]
    for n in (256,1024,65536):
        steps=0
        for p in range(2,isqrt(n-1)+1):
            m=p*p; observed=[]
            while True:
                assert p*p<=m<n and m%p==0
                observed.append(m)
                total=m+p
                r=total&65535
                flag=1+int(total>65535)
                done=(flag==2) if n==65536 else bool(r&(65536-n))
                assert done==(total>=n)
                steps+=1
                if done:
                    # Preserve wrapped .3/.12 and carry flag on exit.
                    last=observed[-1]
                    assert last+p>=n and last<n
                    assert r==(last+p)%65536
                    assert flag==(2 if last+p>=65536 else 1)
                    break
                assert 0<r<n and r>m
                m=r
            assert observed==list(range(p*p,n,p))
        rows.append(dict(bound=n,iterations=steps))
    return rows

def fixtures():
    t,oracle,count=full_register_fixture()
    yield "random-registers",t,oracle,count,0,None
    for label in (1000,1009,1010,1030,1039,1040):
        for a,b in ((0,0),(1,65535),(65535,1),(65535,65535),(42,13)):
            lines=["DO .4 <- #77","DO .5 <- #88","DO .6 <- #99",
                   f"DO .1 <- #{a}",f"DO .2 <- #{b}",f"DO ({label}) NEXT",
                   "DO .11 <- .3","DO READ OUT .1 + .2 + .3 + .4 + .5 + .6 + .11"]
            v=a+b if label in (1000,1009) else a-b if label==1010 else a*b if label in (1030,1039) else a//b if b else 0
            error=b"ICL000I" if label in (1000,1030) and v>65535 else None
            flag=(2 if v>65535 else 1) if label in (1009,1039) else 77
            oracle=None if error else "".join(f"{x}\n" for x in (a,b,v&65535,flag,88,99,v&65535)).encode()
            yield f"registers-{label}-{a}-{b}",prog(lines),oracle,1,0,error
    t=source("sieve",65536)
    yield "sieve-full",t,expected("sieve",65536),6,1,None
    yield "sieve-medium",source("sieve",1024),expected("sieve",1024),6,0,None
    yield "sieve-small",source("sieve",256),expected("sieve",256),6,0,None
    yield "zero-prime",t.replace(".11 <- #2",".11 <- #0",1),None,6,0,b"ICL241I"
    yield "wrong-flag",t.replace(".4~#2",".4~#1"),None,6,0,None
    yield "postwrap-read",t.replace("DO .14 <- .4~#2","DO .15 <- ,1 SUB .12\nDO .14 <- .4~#2"),None,6,0,b"ICL241I"
    yield "deep-stack",deep_program(80),None,0,0,b"ICL123I"
    yield "alternate-label",prog(["DO .1 <- #4","(22000) DO .2 <- #5","DO (1009) NEXT","DO .11 <- .3","DO READ OUT .11"]),b"9\n",0,0,None
    yield "alias",prog(["DO .12 <- #7","DO .14 <- .13/.12","DO .1 <- .13","DO .2 <- #1","DO (1009) NEXT","DO .11 <- .3","DO READ OUT .11"]),b"8\n",0,0,None
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();os.environ.update(ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree));rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-fusion-") as tmp:
        d=Path(tmp);base=["gcc","-O2","-I"+str(tree),"-L"+str(tree)]
        for name,t,oracle,sites,ranges,error in fixtures():
            if a.case and not any(name.startswith(c) for c in a.case):continue
            args=(str(tree/"ick"),base,d,t);lib=tree/"pit/lib/syslib.i"
            off=compile_run(*args,["-b","-Of"],lib);on=compile_run(args[0],[*base,"-DICK_EXPERIMENTAL_FUSION"],d,t,["-b","-OfN"],lib)
            c=(d/"program.c").read_text()
            disabled=compile_run(args[0],[*base,"-DICK_DISABLE_FUSION"],d,t,["-b","-OfN"],lib)
            assert off[1]==on[1]==disabled[1],(name,off,on,disabled)
            if name in ("random-registers","sieve-full","zero-prime","wrong-flag","postwrap-read","registers-1000-65535-1"):
                for flag in ("ICK_DISABLE_NATIVE_FLOW","ICK_DISABLE_SCALAR_DATAFLOW","ICK_DISABLE_FUSION"):
                    alt=compile_run(args[0],[*base,"-DICK_EXPERIMENTAL_FUSION","-D"+flag],d,t,["-b","-OfN"],lib)
                    assert alt[1]==off[1],(name,flag,off,alt)
            if oracle is not None:assert on[1]==(0,oracle,[]),(name,on)
            if error:assert any(x.startswith(error) for x in on[1][2]),(name,on)
            assert c.count("proved fused arithmetic block")==sites,(name,sites,c.count("proved fused arithmetic block"))
            assert c.count("proved overflow induction bounds")==ranges,(name,ranges)
            row=dict(case=name,sites=sites,ranges=ranges,exit=on[1][0],lines=len(on[1][1].splitlines()))
            rows.append(row);print(row,flush=True)
        tree_source=tree/"pit/tests/permute.i"
        for name,t,opts,lib,oracle in (
            ("trace-excluded",source("arithmetic",20),["-b","-Of","-w"],"-lick",b"60\n"),
            ("backtracking",tree_source.read_text(),["-b","-m"],"-lickmt",None)):
            if a.case and not any(name.startswith(c) for c in a.case):continue
            off=compile_run(str(tree/"ick"),base,d,t,opts,tree/"pit/lib/syslib.i",lib)
            on=compile_run(str(tree/"ick"),[*base,"-DICK_EXPERIMENTAL_FUSION"],d,t,[*opts,"-N"],tree/"pit/lib/syslib.i",lib)
            assert off[1]==on[1] and (oracle is None or on[1]==(0,oracle,[]))
            assert "proved fused arithmetic block" not in (d/"program.c").read_text()
            if name=="backtracking":assert len(on[1][1].splitlines())==5040
            rows.append(dict(case=name,sites=0,ranges=0,exit=on[1][0],lines=len(on[1][1].splitlines())))
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
    a.output.with_name("fusion-relational-model.json").write_text(json.dumps(relational_model(),indent=2)+"\n")
if __name__=="__main__":main()
