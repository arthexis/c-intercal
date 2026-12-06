"""Matched generated-C compilation profiles; no production default change."""
import argparse,json,os,re,statistics,subprocess,tempfile,time
from pathlib import Path
from compiler_contract import polite
from run import ROOT,compile_command,run,expected
from ick_source import source
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--previous",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();prior=a.previous.resolve();rows=[]
    env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
    with tempfile.TemporaryDirectory(prefix="ick-profiles-") as tmp:
        d=Path(tmp);f=d/"program.i";c=f.with_suffix(".c");measure=d/"measure"
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(measure)],d)
        for case in a.case or ("startup","arithmetic","control","arrays","stash","alias","sieve"):
            n=65536 if case=="sieve" else 20000
            b=1 if case in ("startup","sieve") else 25
            oracle=b"0\n" if case=="control" else (f"{(n*(n+1)//2*b)&65535}\n".encode() if case=="arrays" else expected(case,n*b))
            f.write_text(source(case,n,batches=b));texts=[]
            for compiler in (prior,tree/"ick"):
                c.unlink(missing_ok=True);subprocess.run([str(compiler),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
                texts.append(c.read_text())
            def normalize(t):
                # Legacy overloaded getter/setter names contain AST addresses.
                # Preserve identity relationships while removing ASLR variation.
                names={}
                def rename(m):
                    return m[1]+str(names.setdefault(m[2],len(names)))
                t=re.sub(r"\b(ick_o[gs])([0-9a-f]+)\b",rename,t)
                return re.sub(r"^[ \t]+","",re.sub(r"^[ \t]*NF\d+:;\n","",t.split("\n",1)[1],flags=re.M),flags=re.M)
            assert normalize(texts[0])==normalize(texts[1]),case
            labels=set(re.findall(r"^[ \t]*NF(\d+):;",texts[1],re.M))
            refs=set(re.findall(r"goto NF(\d+);",texts[1]))
            assert labels==refs,(case,labels-refs,refs-labels)
            modes=[("-O0",[]),("-Og",[]),("-O1",[]),("-O2",[]),("-O1-fusion",["-DICK_EXPERIMENTAL_FUSION"]),("-O2-fusion",["-DICK_EXPERIMENTAL_FUSION"])]
            data={m:dict(case=case,profile=m,compile_ms=[],runtime_ms=[],previous_c_bytes=len(texts[0].encode()),generated_c_bytes=len(texts[1].encode()),previous_body_bytes=len(texts[0].split("\n",1)[1].encode()),generated_body_bytes=len(texts[1].split("\n",1)[1].encode()),removed_labels=len(re.findall(r"^[ \t]*NF\d+:;",texts[0],re.M))-len(labels)) for m,_ in modes}
            for i in range(3):
                for m,extra in modes[i:]+modes[:i]:
                    exe=d/m[1:]
                    level=m.split("-fusion")[0]
                    data[m]["compile_ms"].append(compile_command(["gcc",level,*extra,"-I"+str(tree),str(c),str(tree/"libick.a"),"-o",str(exe)],d)/1e6)
                    data[m]["executable_bytes"]=exe.stat().st_size
            for i in range(5):
                for m,_ in modes[i:]+modes[:i]:
                    out,s=run([str(d/m[1:]),"+wimpmode"],d,30,measure);assert out==oracle,(case,m,out[:100])
                    data[m]["runtime_ms"].append(s["cpu_seconds"]*1000)
            for row in data.values():
                for key in ("compile_ms","runtime_ms"):row["median_"+key]=statistics.median(row[key])
                rows.append(row);print({k:v for k,v in row.items() if not isinstance(v,list)},flush=True)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
