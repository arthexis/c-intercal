"""Deterministic mixed-width, array, rebinding and control-flow audit."""
import argparse,json,os,random,subprocess,tempfile
from pathlib import Path
from compiler_contract import polite
from random_audit import program,execute
from sanitizer_build import SAN
from run import expected,compile_command
from ick_source import source
def mingle(a,b):
    return sum(((a>>i)&1)<<(2*i+1) | ((b>>i)&1)<<(2*i) for i in range(16))
def mixed(seed):
    r=random.Random(seed);a,b,c,d=[r.randrange(65536) for _ in range(4)]
    x,y=mingle(a,b),mingle(c,d);i=r.randint(1,8)
    return polite(["DO ;1 <- #8",f"DO :11 <- #{a}$#{b}",f"DO ;1 SUB #{i} <- :11",
        "DO STASH :11",f"DO :11 <- #{c}$#{d}","DO STASH ;1",f"DO ;1 SUB #{i} <- :11",
        f"DO READ OUT :11 + ;1 SUB #{i}","DO RETRIEVE :11","DO RETRIEVE ;1",
        f"DO READ OUT :11 + ;1 SUB #{i}","DO GIVE UP"]),f"{y}\n{y}\n{x}\n{x}\n".encode()
def alias(seed):
    r=random.Random(seed);a,b,c,d=[r.randrange(65536) for _ in range(4)]
    return polite([f"DO .11 <- #{a}",f"DO .12 <- #{b}","DO .14 <- .13/.11",
        "DO STASH .13","DO .14 <- .13/.12",f"DO .13 <- #{c}","DO RETRIEVE .13",
        f"DO .13 <- #{d}","DO READ OUT .11 + .12 + .13","DO GIVE UP"]),f"{d}\n{c}\n{d}\n".encode()
def cases(seeds):
    for seed in range(seeds):
        yield f"mixed-{seed}",*mixed(seed),["-b","-Of"],"libick.a"
        yield f"alias-{seed}",*alias(seed),["-b","-Of"],"libick.a"
        n=random.Random(seed+100).randint(4,100)
        yield f"loop-{seed}",source("arrays",n),expected("arrays",n),["-b","-Of"],"libick.a"
    for seed in range(seeds,2*seeds):
        yield f"snapshot-{seed}",*program(seed),["-b","-Of"],"libick.a"
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--stock",type=Path,required=True);p.add_argument("--sanitized",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--seeds",type=int,default=8);p.add_argument("--case",action="append");a=p.parse_args()
    tree,stock,san=map(Path.resolve,(a.tree,a.stock,a.sanitized));rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-full-audit-") as tmp:
        root=Path(tmp)
        for name,t,oracle,flags,lib in cases(a.seeds):
            if a.case and name not in a.case:continue
            banner=None
            for mode,tr,compiler,library,opts in (("stock",stock,stock/"ick",stock/lib,[]),("native",tree,tree/"ick",tree/lib,[]),("sanitized",tree,san/"ick",san/lib,SAN+["-no-pie","-DICK_EXPERIMENTAL_FUSION"])):
                d=root/(name+"-"+mode);d.mkdir();f=d/"program.i";f.write_text(t)
                env=dict(os.environ,ICKINCLUDEDIR=str(tr),ICKLIBDIR=str(tr),ICKCSKELDIR=str(tr),ICKSYSDIR=str(tr/"pit/lib"),ASAN_OPTIONS="detect_leaks=0:halt_on_error=1",UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
                q=subprocess.run([str(compiler),*flags,*([] if mode=="stock" else ["-N"]),"-c",f.name],cwd=d,env=env,capture_output=True,timeout=30)
                assert q.returncode==0 and b"runtime error:" not in q.stderr and b"AddressSanitizer" not in q.stderr,(name,mode,q.stderr)
                exe=d/"program";compile_command(["gcc","-O2",*opts,"-I"+str(tr),str(f.with_suffix(".c")),str(library),"-o",str(exe)],d)
                q=subprocess.run([str(exe),"+wimpmode"],cwd=d,env=env,capture_output=True,timeout=30)
                if mode=="stock":banner=q.stderr
                assert (q.returncode,q.stdout,q.stderr)==(0,oracle,banner),(name,mode,q)
            rows.append(dict(case=name,lines=len(oracle.splitlines()),modes=3));print(rows[-1],flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
