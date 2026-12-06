"""Compare explicit indexed page-COW with whole-buffer COW, outside runtime."""
import argparse,json,os,re,statistics,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run import ROOT,compile_command,run
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-page-") as tmp:
        d=Path(tmp);here=Path(__file__).resolve().parent
        base=["gcc","-O2",str(here/"page_snapshot.c")]
        for name,extra in (("bench",[]),("alloc",[str(here/"array_alloc.c"),"-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc"])):
            compile_command([*base,*extra,"-o",str(d/name)],d)
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        for w in ("read","sparse","dense"):
            oracle=b"44800\n" if w=="read" else b"246400\n"
            for mode in ("whole","page"):
                args=[mode,w]
                q=subprocess.run([str(d/"alloc"),*args],capture_output=True,check=True,timeout=30)
                assert q.stdout==oracle
                count,size=map(int,re.search(rb"ALLOC (\d+) (\d+)",q.stderr).groups())
                samples=[]
                for i in range(3):
                    out,s=run([str(d/"bench"),*args],d,30,d/"measure")
                    assert out==oracle;samples.append(s)
                row=dict(workload=w,mode=mode,allocations=count,requested_bytes=size,samples=samples,
                         median_cpu_seconds=statistics.median(s["cpu_seconds"] for s in samples),
                         median_rss_kib=statistics.median(s["max_rss_kib"] for s in samples))
                print(w,mode,count,size,row["median_cpu_seconds"],row["median_rss_kib"],flush=True);rows.append(row)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,elements=65537,page_elements=2048,depth=64,rounds=100,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
