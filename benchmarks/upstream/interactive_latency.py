"""Uncached end-to-end compile distributions and output checks."""
import argparse,json,math,os,statistics,subprocess,tempfile,time
from pathlib import Path
from compiler_contract import polite
from run import ROOT,compile_command,run,expected
from ick_source import source
MODES={
    "full-Og":("0","0",["-Og"]),
    "compact-Og":("1","0",["-Og"]),
    "shared-Og":("1","1",["-Og"]),
    "shared-O1":("1","1",["-O1"]),
    "shared-O1-lite":("1","1",["-O1","-fno-tree-dominator-opts","-fno-tree-fre"]),
}
def stats(x):
    return dict(median=statistics.median(x),p95=sorted(x)[math.ceil(.95*len(x))-1],worst=max(x))
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");p.add_argument("--mode",action="append",choices=MODES);p.add_argument("--samples",type=int,default=20);a=p.parse_args()
    if a.samples<20:p.error("at least 20 samples for nearest-rank p95")
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-latency-") as tmp:
        d=Path(tmp);f=d/"program.i";c=f.with_suffix(".c");measure=d/"measure"
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(measure)],d)
        for case in a.case or ("startup","arithmetic","control","arrays","stash","alias","sieve"):
            n=65536 if case=="sieve" else 20000;b=1 if case in ("startup","sieve") else 25
            oracle=b"0\n" if case=="control" else (f"{n*(n+1)//2*b%65536}\n".encode() if case=="arrays" else expected(case,n*b))
            f.write_text(source(case,n,batches=b))
            keys=a.mode or list(MODES)
            data={k:dict(case=case,mode=k,codegen_ms=[],gcc_ms=[],total_ms=[],cpu_ms=[]) for k in keys}
            for i in range(a.samples):
                for k in keys[i%len(keys):]+keys[:i%len(keys)]:
                    compact,shared,flags=MODES[k];r=data[k];exe=d/k
                    env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"),ICK_EXPERIMENTAL_COMPACT_SYSLIB=compact,ICK_EXPERIMENTAL_SHARED_GUARDS=shared)
                    c.unlink(missing_ok=True);exe.unlink(missing_ok=True)
                    start=time.perf_counter_ns()
                    subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
                    mid=time.perf_counter_ns()
                    subprocess.run(["gcc",*flags,"-I"+str(tree),str(c),str(tree/"libick.a"),"-o",str(exe)],cwd=d,check=True,capture_output=True,timeout=60)
                    end=time.perf_counter_ns()
                    r["codegen_ms"].append((mid-start)/1e6);r["gcc_ms"].append((end-mid)/1e6);r["total_ms"].append((end-start)/1e6)
                    r.update(c_bytes=c.stat().st_size,exe_bytes=exe.stat().st_size)
                    out,s=run([str(exe),"+wimpmode"],d,30,measure);assert out==oracle,(case,k,i)
                    r["cpu_ms"].append(s["cpu_seconds"]*1000)
            for r in data.values():
                for key in ("codegen_ms","gcc_ms","total_ms","cpu_ms"):r[key+"_stats"]=stats(r[key])
                r["subsecond_count"]=sum(v<1000 for v in r["total_ms"])
                rows.append(r);print({k:v for k,v in r.items() if not isinstance(v,list)},flush=True)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,samples=a.samples,p95_method="nearest rank",results=rows),indent=2)+"\n")
if __name__=="__main__":main()
