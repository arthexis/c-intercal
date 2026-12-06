"""Paired local snapshot and loop proof timings; separate allocation instrumentation."""
import argparse,json,os,re,statistics,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ick_source import source
from run import ROOT,compile_command,run
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-snapshot-bench-") as tmp:
        d=Path(tmp);env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        for case in a.case or ("stash","scalar-stash","bounded-index"):
            f=d/(case+".i");f.write_text(source(case,20000,batches=25))
            subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,timeout=30)
            c=f.with_suffix(".c")
            assert ("proved loop bounds" if case=="bounded-index" else "proved balanced local snapshot") in c.read_text()
            oracle=f"{500000*(16 if case=='bounded-index' else 7)%65536}\n".encode()
            data={}
            for mode,flags in (("disabled",["-DICK_DISABLE_LOCAL_SNAPSHOT","-DICK_DISABLE_LOOP_BOUNDS","-DICK_DISABLE_INLINE_ARRAY"]),("enabled",[])):
                for name,extra in (("bench",[]),("alloc",[str(Path(__file__).with_name("array_alloc.c").resolve()),"-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc"])):
                    compile_command(["gcc","-O2",*flags,"-I"+str(tree),str(c),*extra,str(tree/"libick.a"),"-o",str(d/(mode+"-"+name))],d)
                q=subprocess.run([str(d/(mode+"-alloc")),"+wimpmode"],capture_output=True,check=True,timeout=30)
                assert q.stdout==oracle
                calls,size=map(int,re.search(rb"ALLOC (\d+) (\d+)",q.stderr).groups())
                data[mode]=dict(case=case,mode=mode,allocations=calls,requested_bytes=size,samples=[])
            for i in range(3):
                for mode in (("disabled","enabled") if i%2==0 else ("enabled","disabled")):
                    out,s=run([str(d/(mode+"-bench")),"+wimpmode"],d,30,d/"measure");assert out==oracle;data[mode]["samples"].append(s)
            for r in data.values():
                for metric in ("cpu_seconds","max_rss_kib"):r["median_"+metric]=statistics.median(s[metric] for s in r["samples"])
                print(r,flush=True);rows.append(r)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
