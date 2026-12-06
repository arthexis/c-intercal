"""Paired array allocation traffic and uninstrumented timing/RSS."""
import argparse,json,os,re,statistics,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run import ROOT,compile_command,run
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-array-") as tmp:
        d=Path(tmp);here=Path(__file__).resolve().parent
        base=["gcc","-O2","-I"+str(tree),str(here/"array_bench.c")]
        for name,extra in (("bench",[]),("alloc",[str(here/"array_alloc.c"),"-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc"])):
            compile_command([*base,*extra,str(tree/"libick.a"),"-o",str(d/name)],d)
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        for workload in ("read","one-write","all-write"):
            oracle=(b"985600\n" if workload=="all-write" else b"179200\n")
            for mode in ("stock","cow"):
                args=[mode,workload]
                q=subprocess.run([str(d/"alloc"),*args],capture_output=True,check=True,timeout=30)
                if q.stdout!=oracle:raise RuntimeError(f"{workload}: {q.stdout!r} != {oracle!r}")
                count,size=map(int,re.search(rb"ALLOC (\d+) (\d+)",q.stderr).groups())
                samples=[]
                for i in range(3):
                    out,s=run([str(d/"bench"),*args],d,30,d/"measure")
                    if out!=oracle:raise RuntimeError("checksum")
                    samples.append(s)
                row=dict(workload=workload,mode=mode,allocations=count,requested_bytes=size,samples=samples,
                         median_cpu_seconds=statistics.median(s["cpu_seconds"] for s in samples),
                         median_rss_kib=statistics.median(s["max_rss_kib"] for s in samples))
                print(row,flush=True);rows.append(row)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,rounds=200,snapshots=64,elements=65536,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
