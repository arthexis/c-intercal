"""Cold, exact warm and distinct edited-source end-to-end latency."""
import argparse,json,os,subprocess,tempfile,time
from pathlib import Path
from cache_session import CompilerSession
from interactive_latency import stats
from ick_source import source
from run import expected
def workload(case,i=0):
    n=65536 if case=="sieve" else 20000+i
    b=1 if case in ("startup","sieve") else 25
    t=source(case,n,batches=b)
    if case=="startup" and i:t=t.replace(".1 <- #0",f".1 <- #{i}",1)
    if case=="sieve" and i:
        # Distinct source and generated assignment, same full prime oracle.
        t=t.replace("DO GIVE UP",f"DO .999 <- #{i}\nDO GIVE UP",1)
    oracle=b"0\n" if case=="control" else (f"{n*(n+1)//2*b%65536}\n".encode() if case=="arrays" else expected(case,n*b))
    return t.encode(),oracle
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");p.add_argument("--mode",action="append",choices=("cold","warm","changed"));p.add_argument("--samples",type=int,default=20);a=p.parse_args()
    if a.samples<20:p.error("need 20 samples")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-session-bench-") as tmp:
        d=Path(tmp);start=time.perf_counter_ns()
        with CompilerSession(a.tree,d/"session",workers=1) as s:
            setup=(time.perf_counter_ns()-start)/1e6
            exe=d/"result"
            for case in a.case or ("startup","arithmetic","control","arrays","stash","alias","sieve"):
                modes=a.mode or ["cold","warm","changed"]
                base,oracle=workload(case)
                if "warm" in modes:
                    r=s.compile(base);assert r["admitted"] and not r["stderr"],case
                data={k:[] for k in modes}
                for i in range(a.samples):
                    for mode in modes[i%len(modes):]+modes[:i%len(modes)]:
                        t,out=workload(case,i+1) if mode=="changed" else (base,oracle)
                        r=s.compile(t,reuse=mode!="cold")
                        assert not r["stderr"] and not r["stdout"],(case,mode)
                        assert r["frontend_hit"]==(mode=="warm"),(case,mode,r["admitted"])
                        if mode=="warm":assert r["object_hit"],case
                        exe.write_bytes(r["executable"]);exe.chmod(0o700)
                        q=subprocess.run([str(exe),"+wimpmode"],capture_output=True,timeout=30)
                        assert q.returncode==0 and q.stdout==out,(case,mode,i)
                        data[mode].append(dict(frontend_hit=r["frontend_hit"],object_hit=r["object_hit"],**r["stages"]))
                for mode,samples in data.items():
                    keys=sorted({k for v in samples for k in v if k.endswith("_ms")})
                    row=dict(case=case,mode=mode,samples=samples,
                        frontend_hits=sum(v["frontend_hit"] for v in samples),
                        object_hits=sum(v["object_hit"] for v in samples),
                        subsecond=sum(v["total_ms"]<1000 for v in samples),
                        stats={k:stats([v.get(k,0) for v in samples]) for k in keys})
                    rows.append(row);print({k:v for k,v in row.items() if k!="samples"},flush=True)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,setup_ms=setup,samples=a.samples,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
