"""Differential induction, stack and dead store contracts."""
import argparse,json,os,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ick_source import source
from compiler_contract import compile_run,deep_program
def fixtures():
    def p(lines):
        lines=lines+["DO GIVE UP"]
        return "\n".join(t.replace("DO ","PLEASE DO ",1) if i<len(lines)//3 else t for i,t in enumerate(lines))+"\n"
    t=source("arrays",16,batches=3)
    yield "unit-stride",t,b"408\n",2,True,None
    # Explicitly widen the array and double only the increment, not decrement.
    wide=t.replace(",1 <- #16",",1 <- #32").replace("DO .1 <- .12\nDO .2 <- #1","DO .1 <- .12\nDO .2 <- #2").replace("DO .1 <- .12\nPLEASE DO .2 <- #1","DO .1 <- .12\nPLEASE DO .2 <- #2")
    assert wide!=t
    yield "stride-two",wide,b"768\n",2,True,None
    yield "short-array",t.replace(",1 <- #16",",1 <- #15"),None,0,True,b"ICL241I"
    yield "zero-count",t.replace(".20 <- #16",".20 <- #0"),None,0,True,b"ICL241I"
    yield "overflow-index",t.replace(",1 <- #16",",1 <- #65535").replace(".12 <- #1",".12 <- #65535"),None,0,True,b"ICL000I"
    yield "alternate-entry",t.replace("DO .20 <- #16","DO (20002) NEXT\nDO .20 <- #16",1),None,0,True,b"ICL241I"
    lines=t.splitlines()
    lines=[line.split(".30 <-")[0]+".30 <- #3" if ".30 <-" in line else line for line in lines]
    yield "nonbinary-resume","\n".join(lines)+"\n",None,0,False,None
    yield "deep-stack",deep_program(80),None,0,False,b"ICL123I"
    yield "dead-store",p(["DO .11 <- #99","DO .11 <- #7","DO READ OUT .11"]),b"7\n",0,False,None
    yield "live-store",p(["DO .11 <- #99","DO .11 <- .11","DO READ OUT .11"]),b"99\n",0,False,None
    yield "ignored",p(["DO .11 <- #7","DO IGNORE .11","DO .11 <- #99","DO .11 <- #5","DO READ OUT .11"]),b"7\n",0,False,None
    yield "rebind",p(["DO .11 <- #7","DO .13 <- .12/.11","DO .12 <- #99","DO .12 <- #5","DO READ OUT .11"]),b"5\n",0,False,None
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();os.environ.update(ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree));rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-induction-") as tmp:
        d=Path(tmp);base=["gcc","-O2","-I"+str(tree),"-L"+str(tree)]
        for name,t,oracle,ranges,shallow,error in fixtures():
            if a.case and name not in a.case:continue
            args=(str(tree/"ick"),base,d,t);lib=tree/"pit/lib/syslib.i"
            off=compile_run(*args,["-b","-Of"],lib);on=compile_run(*args,["-b","-OfN"],lib)
            c=(d/"program.c").read_text()
            disabled=compile_run(args[0],[*base,"-DICK_DISABLE_INDUCTION"],d,t,["-b","-OfN"],lib)
            assert off[1]==on[1]==disabled[1],(name,off,on,disabled)
            if name in ("unit-stride","stride-two","overflow-index","short-array"):
                legacy=compile_run(args[0],[*base,"-DICK_DISABLE_NATIVE_FLOW"],d,t,["-b","-OfN"],lib)
                assert off[1]==legacy[1],(name,off,legacy)
            if oracle is not None:assert on[1]==(0,oracle,[]),(name,on)
            if error:assert any(x.startswith(error) for x in on[1][2]),(name,on)
            assert c.count("proved affine induction bounds")==ranges,(name,ranges)
            assert ("ICK_SHALLOW(ick_nextindex" in c)==shallow,name
            if name=="dead-store":assert "proved dead scalar store" in c
            if name in ("live-store","ignored","rebind"):assert "proved dead scalar store" not in c
            row=dict(case=name,ranges=ranges,shallow=c.count("ICK_SHALLOW(ick_nextindex"),dead=c.count("proved dead scalar store"),exit=on[1][0]);rows.append(row);print(row,flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
