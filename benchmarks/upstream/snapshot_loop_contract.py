"""Balanced local snapshots and loop bounds: stock, native, forced fallback."""
import argparse,json,os,tempfile
from pathlib import Path
from compiler_contract import compile_run,polite
def fixtures():
    def p(lines): return "\n".join(t.replace("DO ","PLEASE DO ",1) if i<len(lines+["DO GIVE UP"])//3 else t for i,t in enumerate(lines+["DO GIVE UP"]))+"\n"
    yield "scalar",p(["DO .11 <- #7","DO STASH .11","DO .11 <- #99","DO RETRIEVE .11","DO READ OUT .11"]),b"7\n",2,False,None
    yield "wide",p(["DO :11 <- #65535$#65535","DO STASH :11","DO :11 <- #9","DO RETRIEVE :11","DO READ OUT :11"]),b"4294967295\n",2,False,None
    yield "element",p(["DO ,1 <- #32769","DO ,1 SUB #32769 <- #7","DO STASH ,1","DO ,1 SUB #32769 <- #99","DO RETRIEVE ,1","DO READ OUT ,1 SUB #32769"]),b"7\n",2,False,None
    yield "wide-element",p(["DO ;1 <- #16385","DO ;1 SUB #16385 <- #65535$#65535","DO STASH ;1","DO ;1 SUB #16385 <- #99","DO RETRIEVE ;1","DO READ OUT ;1 SUB #16385"]),b"4294967295\n",2,False,None
    yield "bad-index",p(["DO ,1 <- #16","DO STASH ,1","DO ,1 SUB #17 <- #99","DO RETRIEVE ,1"]),None,2,False,b"ICL241I"
    yield "nested",p(["DO .11 <- #7","DO STASH .11","DO .11 <- #9","DO STASH .11","DO .11 <- #99","DO RETRIEVE .11","DO READ OUT .11","DO RETRIEVE .11","DO READ OUT .11"]),b"9\n7\n",0,False,None
    yield "underflow",p(["DO .11 <- #7","DO RETRIEVE .11"]),None,0,False,b"ICL436I"
    yield "join",p(["DO .11 <- #7","DO (20001) NEXT","DO STASH .11","(20001) DO .11 <- #99","DO RETRIEVE .11"]),None,0,False,b"ICL436I"
    yield "ignore",p(["DO .11 <- #7","DO IGNORE .11","DO STASH .11","DO .11 <- #99","DO RETRIEVE .11","DO READ OUT .11"]),b"7\n",0,False,None
    yield "rebind",p(["DO .11 <- #7","DO .13 <- .12/.11","DO STASH .12","DO .12 <- #99","DO RETRIEVE .12","DO READ OUT .11"]),b"99\n",0,False,None
    yield "range-loop",p(["DO ,1 <- #16","DO .11 <- #2","DO (20001) NEXT","(20001) DO FORGET #1","DO ,1 SUB .11 <- #7","DO .11 <- #3","DO ,1 SUB .11 <- #8","DO READ OUT ,1 SUB .11"]),b"8\n",0,True,None
    yield "range-zero",p(["DO ,1 <- #16","DO .11 <- #2","DO (20001) NEXT","(20001) DO FORGET #1","DO .11 <- #0","DO ,1 SUB .11 <- #7"]),None,0,False,b"ICL241I"
    yield "range-resize",p(["DO ,1 <- #16","DO .11 <- #2","DO (20001) NEXT","(20001) DO FORGET #1","DO ,1 <- #1","DO ,1 SUB .11 <- #7"]),None,0,False,b"ICL241I"
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();os.environ.update(ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree));rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-snapshot-") as tmp:
        d=Path(tmp);base=["gcc","-O2","-I"+str(tree),"-L"+str(tree)]
        for name,t,oracle,snap,loop,error in fixtures():
            if a.case and name not in a.case:continue
            args=(str(tree/"ick"),base,d,t);lib=tree/"pit/lib/syslib.i"
            off=compile_run(*args,["-b","-Of"],lib);on=compile_run(*args,["-b","-OfN"],lib)
            c=(d/"program.c").read_text()
            disabled=compile_run(args[0],[*base,"-DICK_DISABLE_LOCAL_SNAPSHOT","-DICK_DISABLE_LOOP_BOUNDS","-DICK_DISABLE_INLINE_ARRAY"],d,t,["-b","-OfN"],lib)
            assert off[1]==on[1]==disabled[1],(name,off,on,disabled)
            if oracle is not None:assert on[1]==(0,oracle,[]),(name,on)
            if error:assert any(x.startswith(error) for x in on[1][2]),(name,on)
            assert c.count("proved balanced local snapshot")==snap,(name,snap)
            assert ("proved loop bounds" in c)==loop,name
            row=dict(case=name,snapshot_sites=snap,loop_sites=c.count("proved loop bounds"),exit=on[1][0],lines=len(on[1][1].splitlines()))
            rows.append(row);print(row,flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
