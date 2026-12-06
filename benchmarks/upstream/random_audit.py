"""Seeded differential audit against pristine execution and Python state oracle."""
import argparse,json,os,random,subprocess,tempfile
from pathlib import Path
from compiler_contract import polite
from run import compile_command

def program(seed):
    rng=random.Random(seed)
    size=rng.choice((8,256,32769));a=[0]*size;v=0;lines=[f"DO ,1 <- #{size}","DO .11 <- #0"];out=[]
    steps=[(rng.randrange(size),rng.randrange(65536),rng.randrange(6)) for _ in range(18)]
    lines.extend(f"DO ,1 SUB #{i+1} <- #0" for i in sorted({i for i,_,_ in steps}))
    for i,x,kind in steps:
        if kind==0:
            lines.append(f"DO .11 <- #{x}");v=x
        elif kind==1:
            lines.append(f"DO ,1 SUB #{i+1} <- #{x}");a[i]=x
        elif kind==2:
            lines.extend(("DO STASH .11",f"DO .11 <- #{x}","DO RETRIEVE .11"))
        elif kind==3:
            lines.extend(("DO STASH ,1",f"DO ,1 SUB #{i+1} <- #{x}","DO RETRIEVE ,1"))
        elif kind==4:
            lines.extend(("DO STASH ,1",f"DO ,1 SUB #{i+1} <- #{x}","DO STASH ,1",f"DO ,1 SUB #{i+1} <- #0","DO RETRIEVE ,1",f"DO READ OUT ,1 SUB #{i+1}","DO RETRIEVE ,1"));out.append(x)
        else:
            lines.extend(("DO .1 <- .11",f"DO .2 <- #{x}","DO (1009) NEXT","DO .11 <- .3","DO READ OUT .4"));out.append(1+int(v+x>65535));v=(v+x)&65535
        lines.append(f"DO READ OUT .11 + ,1 SUB #{i+1}");out.extend((v,a[i]))
    return polite(lines+["DO GIVE UP"]), "".join(f"{x}\n" for x in out).encode()

def execute(tree,d,source,flags,extra=(),objects=()):
    d.mkdir();f=d/"program.i";f.write_text(source)
    env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
    subprocess.run([str(tree/"ick"),*flags,"-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
    c=f.with_suffix(".c");exe=f.with_suffix("")
    compile_command(["gcc","-O2",*extra,"-I"+str(tree),str(c),*objects,str(tree/"libick.a"),"-o",str(exe)],d)
    q=subprocess.run([str(exe),"+wimpmode"],cwd=d,env=dict(env,ASAN_OPTIONS="detect_leaks=0:halt_on_error=1",UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1"),capture_output=True,timeout=30)
    return q.returncode,q.stdout,q.stderr
def main():
    p=argparse.ArgumentParser();p.add_argument("--stock",type=Path,required=True);p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--seeds",type=int,default=12);p.add_argument("--start",type=int,default=0);p.add_argument("--sanitize",action="store_true");a=p.parse_args()
    stock=a.stock.resolve();tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-audit-") as tmp:
        d=Path(tmp);objects=[];san=["-fsanitize=address,undefined","-fno-sanitize-recover=all","-fno-omit-frame-pointer","-g","-no-pie"]
        if a.sanitize:
            # Independent instrumentation controls: use volatile values
            # to prevent the optimizer from removing the invalid accesses.
            for name,body,marker in (
                ("asan","volatile int i=4; int *p=malloc(4*sizeof(int)); p[i]=7; printf(\"%d\\n\",p[i]); free(p);","AddressSanitizer"),
                ("ubsan","volatile int i=INT_MAX; printf(\"%d\\n\",i+1);","runtime error: signed integer overflow")):
                src=d/(name+".c");exe=d/name
                src.write_text("#include <stdlib.h>\n#include <stdio.h>\n#include <limits.h>\nint main(void){"+body+"return 0;}\n")
                compile_command(["gcc","-O1","-fsanitize="+("address" if name=="asan" else "undefined"),*san[1:],str(src),"-o",str(exe)],d)
                q=subprocess.run([str(exe)],capture_output=True,timeout=10,env=dict(os.environ,ASAN_OPTIONS="detect_leaks=0:halt_on_error=1",UBSAN_OPTIONS="halt_on_error=1"))
                assert q.returncode and marker.encode() in q.stderr,(name,q)
            for name in ("cesspool","fiddle"):
                o=d/(name+".o");compile_command(["gcc","-O1",*san,"-fcommon","-DHAVE_CONFIG_H","-DICK_HAVE_STDINT_H=1","-I"+str(tree),"-I"+str(tree/"src"),"-c",str(tree/"src"/(name+".c")),"-o",str(o)],d);objects.append(str(o))
        for seed in range(a.start,a.start+a.seeds):
            t,oracle=program(seed);modes=[("stock",stock,["-b","-Of"],[],[]),("native",tree,["-b","-OfN"],[],[]),("fusion",tree,["-b","-OfN"],["-DICK_EXPERIMENTAL_FUSION"],[]),("disabled",tree,["-b","-OfN"],["-DICK_DISABLE_INDUCTION","-DICK_DISABLE_LOCAL_SNAPSHOT","-DICK_DISABLE_SCALAR_DATAFLOW","-DICK_DISABLE_ARRAY_COW","-DICK_DISABLE_NATIVE_FLOW"],[])]
            if a.sanitize:modes.append(("sanitized",tree,["-b","-OfN"],[*san,"-DICK_EXPERIMENTAL_FUSION"],objects))
            for name,tr,flags,extra,obj in modes:
                q=execute(tr,d/f"{seed}-{name}",t,flags,extra,obj)
                if name=="stock":banner=q[2]
                assert q==(0,oracle,banner),(seed,name,q)
            rows.append(dict(seed=seed,modes=[m[0] for m in modes],lines=len(oracle.splitlines())));print(rows[-1],flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
