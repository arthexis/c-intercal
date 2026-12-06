"""Experimental fused-block differential contracts. No compiler defaults changed."""
import argparse
import json
import os
import random
import tempfile
from pathlib import Path
from compiler_contract import compile_run, deep_program, polite
from ick_source import source
from run import expected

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

def fixtures(tree):
    t,oracle,count=full_register_fixture()
    yield "registers",t,oracle,count,None,["-b","-Of"],"-lick"
    for n in (256,1024,65536):
        yield f"sieve-{n}",source("sieve",n),expected("sieve",n),None,None,["-b","-Of"],"-lick"
    for label,a,b in ((1000,65535,1),(1030,256,256)):
        yield f"overflow-{label}",polite(block(label,a,b)+["DO GIVE UP"]),None,1,b"ICL000I",["-b","-Of"],"-lick"
    yield "deep-stack",deep_program(80),None,0,b"ICL123I",["-b","-Of"],"-lick"
    yield "alias",source("alias",20),b"20\n",0,None,["-b","-Of"],"-lick"
    yield "trace-excluded",source("arithmetic",20),b"60\n",0,None,["-b","-Of","-w"],"-lick"
    yield "backtracking",(tree/"pit/tests/permute.i").read_text(),None,0,None,["-b","-m"],"-lickmt"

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

def run_contracts(tree,output):
    tree=tree.resolve()
    os.environ.update(ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree))
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-fusion-") as tmp:
        d=Path(tmp);base=["gcc","-O2","-I"+str(tree),"-L"+str(tree)]
        for name,t,oracle,count,error,flags,lib in fixtures(tree):
            results=[]
            for mode,opts,extra in (("ordinary",flags,[]),
                ("native",[*flags,"-N"],[]),
                ("fusion",[*flags,"-N"],["-DICK_EXPERIMENTAL_FUSION"]),
                ("legacy-flow",[*flags,"-N"],["-DICK_EXPERIMENTAL_FUSION","-DICK_DISABLE_NATIVE_FLOW"])):
                sub=d/(name+"-"+mode);sub.mkdir()
                result=compile_run(str(tree/"ick"),base+extra,sub,t,opts,tree/"pit/lib/syslib.i",lib)
                results.append(result[1])
                if mode=="fusion":
                    sites=(sub/"program.c").read_text().count("experimental fused arithmetic block")
            assert results.count(results[0])==len(results),(name,results)
            if oracle is not None:
                assert results[0]==(0,oracle,[]),(name,results[0])
            if count is not None:
                assert sites==count,(name,sites,count)
            else:
                assert sites>0,(name,sites)
            if error:
                assert any(x.startswith(error) for x in results[0][2]),(name,results[0])
            if name=="backtracking":
                assert len(results[0][1].splitlines())==5040
            row=dict(case=name,fusion_sites=sites,exit=results[0][0],lines=len(results[0][1].splitlines()))
            rows.append(row);print(row,flush=True)
    output.write_text(json.dumps(rows,indent=2)+"\n")
    output.with_name("fusion-relational-model.json").write_text(json.dumps(relational_model(),indent=2)+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();run_contracts(a.tree,a.output)

if __name__=="__main__":
    main()
