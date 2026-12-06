"""Measure end-to-end generation plus GCC build, and executable performance."""
import argparse,json,os,statistics,subprocess,tempfile,time
from pathlib import Path
from compiler_contract import polite
from run import ROOT,compile_command,run,expected
from ick_source import source
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-compact-bench-") as tmp:
        d=Path(tmp);f=d/"program.i";c=f.with_suffix(".c");measure=d/"measure"
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(measure)],d)
        for case in a.case or ("arithmetic","arrays","stash","alias","sieve"):
            n=65536 if case=="sieve" else 20000;b=1 if case=="sieve" else 25
            oracle=f"{n*(n+1)//2*b%65536}\n".encode() if case=="arrays" else expected(case,n*b)
            f.write_text(source(case,n,batches=b))
            modes=[(mode,level) for level in ("-Og","-O1","-O2") for mode in ("full","compact")]
            data={k:dict(case=case,mode=k[0],profile=k[1],codegen_ms=[],build_ms=[],total_ms=[],cpu_ms=[]) for k in modes}
            for i in range(3):
                for key in modes[i:]+modes[:i]:
                    mode,level=key;r=data[key];exe=d/(mode+level)
                    env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"),ICK_EXPERIMENTAL_COMPACT_SYSLIB="1" if mode=="compact" else "0")
                    start=time.perf_counter_ns();c.unlink(missing_ok=True)
                    subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
                    r["codegen_ms"].append((time.perf_counter_ns()-start)/1e6)
                    r["build_ms"].append(compile_command(["gcc",level,"-I"+str(tree),str(c),str(tree/"libick.a"),"-o",str(exe)],d)/1e6)
                    r["total_ms"].append((time.perf_counter_ns()-start)/1e6)
                    r.update(c_bytes=c.stat().st_size,exe_bytes=exe.stat().st_size)
            for i in range(5):
                for key in modes[i:]+modes[:i]:
                    out,s=run([str(d/("".join(key))),"+wimpmode"],d,30,measure)
                    assert out==oracle,(case,key,out[:100]);data[key]["cpu_ms"].append(s["cpu_seconds"]*1000)
            for r in data.values():
                for k in ("codegen_ms","build_ms","total_ms","cpu_ms"):r["median_"+k]=statistics.median(r[k])
                rows.append(r);print({k:v for k,v in r.items() if not isinstance(v,list)},flush=True)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
