"""Separate compiler, preprocessor, C optimizer and linker costs and sizes."""
import argparse,hashlib,json,os,re,statistics,subprocess,tempfile,time
from pathlib import Path
from compiler_contract import polite
from ick_source import source

def timed(cmd,d,env):
    start=time.perf_counter_ns()
    q=subprocess.run(cmd,cwd=d,env=env,capture_output=True,check=True,timeout=60)
    return (time.perf_counter_ns()-start)/1e6

def main():
    p=argparse.ArgumentParser();p.add_argument("--stock",type=Path,required=True);p.add_argument("--tree",type=Path,required=True);p.add_argument("--previous",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");p.add_argument("--codegen-only",action="store_true");a=p.parse_args()
    tree=a.tree.resolve();stock=a.stock.resolve();prior=a.previous.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-compile-") as tmp:
        d=Path(tmp);f=d/"program.i";c=d/"program.c";pp=d/"program.pp";obj=d/"program.o";exe=d/"program"
        for case,t in (("arithmetic",source("arithmetic",20000,batches=25)),("sieve",source("sieve",65536)),("fusion-stress",polite(["DO .11 <- #0"]+["DO .1 <- .11","DO .2 <- #1","DO (1009) NEXT","DO .11 <- .3"]*990+["DO READ OUT .11","DO GIVE UP"]))):
            if a.case and case not in a.case:continue
            f.write_text(t);data={}
            modes=[("stock",stock,stock/"ick",["-b","-Of"]),("default",tree,tree/"ick",["-b","-Of"]),("previous",tree,prior,["-b","-OfN"]),("native",tree,tree/"ick",["-b","-OfN"])]
            for i in range(5):
                for name,tr,compiler,flags in modes[i%4:]+modes[:i%4]:
                    env=dict(os.environ,ICKINCLUDEDIR=str(tr),ICKLIBDIR=str(tr),ICKCSKELDIR=str(tr),ICKSYSDIR=str(tr/"pit/lib"))
                    c.unlink(missing_ok=True)
                    ms=timed([str(compiler),*flags,"-c",f.name],d,env);h=hashlib.sha256(re.sub(rb"^[ \t]+",b"",re.sub(rb"^[ \t]*NF\d+:;\n",b"",c.read_bytes().split(b"\n",1)[1],flags=re.M),flags=re.M)).hexdigest()
                    row=data.setdefault(name,dict(case=case,mode=name,codegen_ms=[],generated_bytes=c.stat().st_size,generated_sha256=h,preprocess_ms=[],cc_ms=[],link_ms=[]))
                    assert row["generated_sha256"]==h,(case,name)
                    row["codegen_ms"].append(ms)
                    if i<3 and case!="fusion-stress" and not a.codegen_only:
                        row["preprocess_ms"].append(timed(["gcc","-E","-I"+str(tr),str(c),"-o",str(pp)],d,env))
                        row["cc_ms"].append(timed(["gcc","-O2","-x","cpp-output","-c",str(pp),"-o",str(obj)],d,env))
                        row["link_ms"].append(timed(["gcc",str(obj),str(tr/"libick.a"),"-o",str(exe)],d,env))
                        row.update(object_bytes=obj.stat().st_size,executable_bytes=exe.stat().st_size)
            assert data["previous"]["generated_sha256"]==data["native"]["generated_sha256"],case
            for row in data.values():
                for key in ("codegen_ms","preprocess_ms","cc_ms","link_ms"):
                    if row[key]:row["median_"+key]=statistics.median(row[key])
                rows.append(row);print({k:v for k,v in row.items() if k.startswith("median_") or k in ("case","mode","generated_bytes","executable_bytes")},flush=True)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
