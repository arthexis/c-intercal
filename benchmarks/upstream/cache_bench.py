"""Cold/warm object cache and compact alias latency, with host counters."""
import argparse,json,os,resource,subprocess,tempfile,time
from pathlib import Path
from object_cache import ObjectCache
from persistent_cache import PersistentCache
from interactive_latency import stats
from ick_source import source
from run import expected
def host():
    data={}
    for line in Path("/proc/vmstat").read_text().splitlines():
        k,v=line.split()
        if k in ("pswpin","pswpout","pgmajfault"):data[k]=int(v)
    data["load1"]=os.getloadavg()[0]
    return data
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");p.add_argument("--mode",action="append");p.add_argument("--samples",type=int,default=20);p.add_argument("--persistent",action="store_true");p.add_argument("--stable-callbacks",action="store_true");p.add_argument("--reopen",action="store_true");a=p.parse_args()
    if a.reopen and not a.persistent:p.error("reopen requires persistent cache")
    if a.samples<20:p.error("need 20 samples")
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-cache-bench-") as tmp:
        d=Path(tmp);start=time.perf_counter_ns()
        cache=(PersistentCache if a.persistent else ObjectCache)(d/"cache")
        setup_ms=(time.perf_counter_ns()-start)/1e6
        f=d/"program.i";c=f.with_suffix(".c")
        for case in a.case or ("startup","arithmetic","control","arrays","stash","alias","sieve"):
            n=65536 if case=="sieve" else 20000;b=1 if case in ("startup","sieve") else 25
            oracle=b"0\n" if case=="control" else (f"{n*(n+1)//2*b%65536}\n".encode() if case=="arrays" else expected(case,n*b))
            f.write_text(source(case,n,batches=b))
            modes=a.mode or (["full-cold","compact-cold","compact-warm"] if case=="alias" else ["compact-cold","compact-warm"])
            data={k:dict(case=case,mode=k,samples=[],hits=0) for k in modes}
            def build(k):
                nonlocal cache
                opened=0.
                if a.reopen:
                    cache.close();begin=time.perf_counter_ns()
                    cache=PersistentCache(d/"cache")
                    opened=(time.perf_counter_ns()-begin)/1e6
                env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"),ICK_EXPERIMENTAL_COMPACT_SYSLIB="1",ICK_EXPERIMENTAL_SHARED_GUARDS="1",ICK_EXPERIMENTAL_STABLE_CALLBACKS="1" if a.stable_callbacks else "0",ICK_EXPERIMENTAL_COMPACT_ALIASES="0" if k=="full-cold" else "1")
                exe=d/"program";c.unlink(missing_ok=True);h=host();r=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter_ns()
                subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,capture_output=True,check=True,timeout=30)
                mid=time.perf_counter_ns();hit,diag=cache.build(d,c,tree,tree/"libick.a",exe,reuse=k.endswith("warm"));end=time.perf_counter_ns()
                u=resource.getrusage(resource.RUSAGE_CHILDREN);h2=host()
                q=subprocess.run([str(exe),"+wimpmode"],cwd=d,capture_output=True,timeout=30);assert q.returncode==0 and q.stdout==oracle,(case,k,q)
                return dict(total_ms=(end-start)/1e6+opened,cache_open_ms=opened,codegen_ms=(mid-start)/1e6,backend_ms=(end-mid)/1e6,child_cpu_ms=1000*(u.ru_utime+u.ru_stime-r.ru_utime-r.ru_stime),child_major_faults=u.ru_majflt-r.ru_majflt,host_before=h,host_after=h2,hit=hit,c_bytes=c.stat().st_size,diagnostics_bytes=len(diag))
            if "compact-warm" in modes:
                build("compact-warm")
                if a.persistent and not a.reopen:
                    cache.close();cache=PersistentCache(d/"cache")
            for i in range(a.samples):
                for k in modes[i%len(modes):]+modes[:i%len(modes)]:
                    v=build(k);data[k]["samples"].append(v);data[k]["hits"]+=v["hit"]
            for r in data.values():
                for key in ("total_ms","codegen_ms","backend_ms","child_cpu_ms","cache_open_ms"):r[key+"_stats"]=stats([v[key] for v in r["samples"]])
                r["subsecond_count"]=sum(v["total_ms"]<1000 for v in r["samples"]);rows.append(r)
                print({k:v for k,v in r.items() if k!="samples"},flush=True)
        if a.persistent:cache.close()
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,samples=a.samples,persistent=a.persistent,stable_callbacks=a.stable_callbacks,reopen=a.reopen,setup_ms=setup_ms,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
