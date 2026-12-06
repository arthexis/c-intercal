"""Compare buffered and per-record flushed C sieve to identical INTERCAL output."""
import argparse,json,os,statistics,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run import ROOT,compile_command,run,expected
from ick_source import source
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    tree=a.tree.resolve()
    with tempfile.TemporaryDirectory(prefix="ick-sieve-io-") as tmp:
        d=Path(tmp);oracle=expected("sieve",65536);cmd={}
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        src=(ROOT/"benchmarks/baseline.c").read_text()
        needle='if (!a[i]) printf("%u\\n", i);'
        assert needle in src
        for mode,content in (("c-buffered",src),("c-flushed",src.replace(needle,'if (!a[i]) { printf("%u\\n", i); fflush(stdout); }'))):
            f=d/(mode+".c");f.write_text(content)
            compile_command(["gcc","-O2",str(f),"-o",str(d/mode)],d)
            cmd[mode]=[str(d/mode),"sieve","65536"]
        f=d/"sieve.i";f.write_text(source("sieve",65536))
        env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
        subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,timeout=30)
        for mode,flags in (("native",[]),("fusion",["-DICK_EXPERIMENTAL_FUSION"])):
            compile_command(["gcc","-O2",*flags,"-I"+str(tree),str(f.with_suffix(".c")),str(tree/"libick.a"),"-o",str(d/mode)],d)
            cmd[mode]=[str(d/mode),"+wimpmode"]
        samples={k:[] for k in cmd}
        for i in range(7):
            keys=list(cmd);keys=keys[i%4:]+keys[:i%4]
            for k in keys:
                out,s=run(cmd[k],d,30,d/"measure");assert out==oracle;samples[k].append(s)
        rows=[dict(mode=k,samples=v,median_cpu_seconds=statistics.median(s["cpu_seconds"] for s in v)) for k,v in samples.items()]
        a.output.write_text(json.dumps(dict(architecture=os.uname().machine,results=rows),indent=2)+"\n")
        print([(r["mode"],r["median_cpu_seconds"]) for r in rows])
if __name__=="__main__":main()
