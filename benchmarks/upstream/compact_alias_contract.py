"""Closed scalar binding admission; compare complete, compact and pristine paths."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from alias_contract import fixtures
from compiler_contract import polite
from run import expected
from ick_source import source
from sanitizer_build import SAN
def cases():
    yield from fixtures()
    yield "loop",source("alias",200),True,b"200\n"
    yield "overflow","DO .11 <- #65535\nDO .14 <- .1/.11\nPLEASE DO .2 <- #1\nDO (1000) NEXT\nDO GIVE UP\n",True,None
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--stock",type=Path,required=True);p.add_argument("--sanitized",type=Path);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();stock=a.stock.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-alias-compact-") as tmp:
        d=Path(tmp);f=d/"program.i";c=f.with_suffix(".c")
        for name,t,eligible,oracle in cases():
            if a.case and name not in a.case:continue
            f.write_text(t);results={};sizes={};modes=[("stock",stock,stock/"ick",stock/"libick.a",["-b","-Of"],"0",[]),("full",tree,tree/"ick",tree/"libick.a",["-b","-OfN"],"0",[]),("compact",tree,tree/"ick",tree/"libick.a",["-b","-OfN"],"1",[])]
            if a.sanitized:
                san=a.sanitized.resolve();modes.append(("sanitized",tree,san/"ick",san/"libick.a",["-b","-OfN"],"1",SAN+["-no-pie"]))
            for mode,tr,compiler,lib,opts,alias,flags in modes:
                env=dict(os.environ,ICKINCLUDEDIR=str(tr),ICKLIBDIR=str(tr),ICKCSKELDIR=str(tr),ICKSYSDIR=str(tr/"pit/lib"),ICK_EXPERIMENTAL_COMPACT_SYSLIB="1",ICK_EXPERIMENTAL_COMPACT_ALIASES=alias,ASAN_OPTIONS="detect_leaks=0:halt_on_error=1",UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
                c.unlink(missing_ok=True);q=subprocess.run([str(compiler),*opts,"-c",f.name],cwd=d,env=env,capture_output=True,check=True,timeout=30)
                assert b"runtime error:" not in q.stderr and b"AddressSanitizer" not in q.stderr
                marker=b"experimental compact canonical syslib" in c.read_bytes()
                assert marker==(eligible and alias=="1"),(name,mode,marker)
                sizes[mode]=c.stat().st_size
                for variant,extra in (("normal",[]),("disabled",["-DICK_DISABLE_NATIVE_FLOW","-DICK_DISABLE_SCALAR_DATAFLOW","-DICK_DISABLE_INDUCTION"])):
                    exe=d/(mode+variant)
                    subprocess.run(["gcc","-Og",*flags,*extra,"-I"+str(tr),str(c),str(lib),"-o",str(exe)],cwd=d,check=True,capture_output=True,timeout=60)
                    for trace in (False,True):
                        q=subprocess.run([str(exe),"+wimpmode",*(["+printflow"] if trace else [])],cwd=d,env=env,capture_output=True,timeout=30)
                        result=(q.returncode,q.stdout,q.stderr);key=(variant,trace)
                        if mode=="stock":results[key]=result
                        else:assert results[key]==result,(name,mode,key,result,results[key])
                        if oracle is not None:assert q.returncode==0 and q.stdout==oracle
                        else:assert b"ICL000I" in q.stderr,(name,mode,result)
            if eligible:assert sizes["compact"]<sizes["full"]
            rows.append(dict(case=name,admitted=eligible,source_bytes=sizes,modes=len(modes)*4));print(rows[-1],flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
