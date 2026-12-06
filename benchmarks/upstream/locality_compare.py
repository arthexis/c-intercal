"""Paired prior/current locality runtime using identical benchmark source."""
import argparse,json,os,re,statistics,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run import ROOT,compile_command,run
BASE="ce9b84956a8b4bea7371720ff554ac6d957edb9e"
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--case",choices=("read","all-write","dense"),action="append")
    a=p.parse_args();tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-locality-") as tmp:
        d=Path(tmp);here=Path(__file__).resolve().parent
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        for mode in ("prior","current"):
            src=d/mode;src.mkdir()
            for f in ("cesspool.c","array-pages.h"):
                content=(ROOT/"src"/f).read_bytes() if mode=="current" else subprocess.check_output(["git","show",BASE+":src/"+f],cwd=ROOT)
                (src/f).write_bytes(content)
            obj=d/(mode+".o")
            compile_command(["gcc","-O2","-fcommon","-DHAVE_CONFIG_H","-DICK_HAVE_STDINT_H=1","-I"+str(tree),"-I"+str(tree/"src"),"-c",str(src/"cesspool.c"),"-o",str(obj)],d)
            for name,extra in (("bench",[]),("alloc",[str(here/"array_alloc.c"),"-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc"])):
                compile_command(["gcc","-O2","-I"+str(tree),str(here/"array_bench.c"),*extra,str(obj),str(tree/"libick.a"),"-o",str(d/(mode+"-"+name))],d)
        for w in a.case or ("read","all-write","dense"):
            args=["auto",w,"65536","64"]
            oracle=f"{12800*(14 if w=='read' else 77)}\n".encode()
            data={}
            for mode in ("prior","current"):
                q=subprocess.run([str(d/(mode+"-alloc")),*args],capture_output=True,check=True,timeout=30)
                assert q.stdout==oracle
                count,size=map(int,re.search(rb"ALLOC (\d+) (\d+)",q.stderr).groups())
                data[mode]=dict(workload=w,mode=mode,allocations=count,requested_bytes=size,samples=[])
            for i in range(3):
                for mode in (("prior","current") if i%2==0 else ("current","prior")):
                    out,s=run([str(d/(mode+"-bench")),*args],d,30,d/"measure");assert out==oracle
                    data[mode]["samples"].append(s)
            for row in data.values():
                row["median_cpu_seconds"]=statistics.median(s["cpu_seconds"] for s in row["samples"])
                row["median_rss_kib"]=statistics.median(s["max_rss_kib"] for s in row["samples"])
                print(w,row["mode"],row["median_cpu_seconds"],row["allocations"],row["requested_bytes"],row["median_rss_kib"],flush=True)
                rows.append(row)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,baseline=BASE,revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),results=rows),indent=2)+"\n")
if __name__=="__main__":main()
