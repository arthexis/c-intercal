"""Paired native flow benchmark; same generated C and runtime in both builds."""
import argparse,hashlib,json,os,statistics,subprocess,sys,tempfile
from pathlib import Path
from compiler_contract import polite
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ick_source import source
from run import ROOT,compile_command,run,expected

def program(case):
    if case in ("control","leaf"):
        t=source("control",20000,batches=25)
        if case=="leaf":
            lines=t.replace("PLEASE ","").splitlines()
            lines.insert(lines.index("DO .1 <- .20"),"DO (21000) NEXT")
            lines[lines.index("DO READ OUT .20")]="DO READ OUT .20 + .11"
            t=polite(lines+["(21000) DO .11 <- .20","DO RESUME #1","DO GIVE UP"])
        return t,b"0\n1\n" if case=="leaf" else b"0\n"
    n=65536 if case=="sieve" else 500000
    return (source("sieve",n) if case=="sieve" else source(case,20000,batches=25),expected(case,n))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--case",choices=("control","leaf","arithmetic","alias","stash","sieve"),required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();tree=a.tree.resolve()
    t,oracle=program(a.case)
    report=dict(case=a.case,iterations=65536 if a.case=="sieve" else 500000,
                architecture=os.uname().machine,load_average=os.getloadavg(),
                compiler_sha256=hashlib.sha256((tree/"ick").read_bytes()).hexdigest(),
                revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),results=[])
    with tempfile.TemporaryDirectory(prefix="ick-flow-bench-") as tmp:
        d=Path(tmp);path=d/"program.i";path.write_text(t)
        env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
        subprocess.run([str(tree/"ick"),"-b","-OfN","-c",path.name],cwd=d,env=env,check=True,timeout=30)
        c=path.with_suffix(".c");text=c.read_text()
        report["flow_sites"]={str(k):text.count(f"/* guarded native flow {k} */") for k in range(1,5)}
        if not sum(report["flow_sites"].values()) or (a.case=="leaf" and not report["flow_sites"]["4"]):raise RuntimeError("no expected specialization")
        measure=d/"measure"
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(measure)],d)
        rows={}
        for name,flags in (("before",["-DICK_DISABLE_NATIVE_FLOW"]),("after",[])):
            compile_command(["gcc","-O2",*flags,"-I"+str(tree),str(c),str(tree/"libick.a"),"-o",str(d/name)],d)
            rows[name]=[]
        for i in range(3):
            for name in (("before","after") if i%2==0 else ("after","before")):
                out,s=run([str(d/name),"+wimpmode"],d,30,measure)
                if out!=oracle:raise RuntimeError(f"{name} incorrect output")
                rows[name].append(s)
        for name,samples in rows.items():
            row=dict(mode=name,samples=samples,median_cpu_seconds=statistics.median(s["cpu_seconds"] for s in samples),median_wall_ns=statistics.median(s["wall_ns"] for s in samples))
            report["results"].append(row);print(name,row["median_cpu_seconds"],flush=True)
    a.output.write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
