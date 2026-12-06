"""Compare exact preprocessed C with PR 21, preserving callback identity."""
import argparse,hashlib,json,os,re,subprocess,tempfile
from pathlib import Path
from compiler_contract import polite
from compact_contract import fixtures
from ick_source import source
SWITCHES=((),("-DICK_EXPERIMENTAL_FUSION",),("-DICK_DISABLE_SCALAR_DATAFLOW",),
          ("-DICK_DISABLE_NATIVE_FLOW","-DICK_DISABLE_INDUCTION","-DICK_DISABLE_LOCAL_SNAPSHOT","-DICK_DISABLE_LOOP_BOUNDS","-DICK_DISABLE_ARRAY_COW"))
def normalize(t):
    names={}
    return re.sub(rb"\b(ick_o[gs])([0-9a-f]+)\b",
        lambda m:m[1]+str(names.setdefault(m[2],len(names))).encode(),t)
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--previous",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--fixtures",action="store_true");p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();prior=a.previous.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-shared-guards-") as tmp:
        d=Path(tmp);custom=d/"custom";custom.mkdir();(custom/"syslib.i").write_bytes((tree/"pit/lib/syslib.i").read_bytes()+b"\n")
        cases=[(name,source(name,65536 if name=="sieve" else 20000,batches=1 if name in ("startup","sieve") else 25),["-b","-OfN"]) for name in ("startup","arithmetic","control","arrays","stash","alias","sieve")]
        cases.append(("stress",polite(["DO .11 <- #0"]+["DO .1 <- .11","DO .2 <- #1","DO (1009) NEXT","DO .11 <- .3"]*990+["DO READ OUT .11","DO GIVE UP"]),["-b","-OfN"]))
        if a.fixtures:cases += [(name,t,opts) for name,t,_,_,_,opts,_,_ in fixtures(tree)]
        for name,t,opts in cases:
            if a.case and name not in a.case:continue
            f=d/"program.i";c=f.with_suffix(".c");f.write_text(t)
            for compact in ("0","1"):
                rowsize=[];hashes=[];has_guard=False
                for label,compiler,shared in (("prior",prior,"0"),("plain",tree/"ick","0"),("shared",tree/"ick","1")):
                    env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(custom if name=="custom-library" else tree/"pit/lib"),ICK_EXPERIMENTAL_COMPACT_SYSLIB=compact,ICK_EXPERIMENTAL_SHARED_GUARDS=shared)
                    c.unlink(missing_ok=True)
                    subprocess.run([str(compiler),*opts,"-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
                    rowsize.append(c.stat().st_size)
                    if label=="shared":has_guard=b"#define ICK_SYSLIB_REGISTERS " in c.read_bytes()
                    h=[]
                    for flags in SWITCHES:
                        out=subprocess.check_output(["gcc","-E","-P",*flags,"-I"+str(tree),str(c)],cwd=d,timeout=30)
                        h.append(hashlib.sha256(normalize(out)).hexdigest())
                    hashes.append(h)
                assert hashes[0]==hashes[1]==hashes[2],(name,compact,hashes)
                row=dict(case=name,compact=compact=="1",source_bytes=rowsize,shared_guard=has_guard,preprocessed_sha256=hashes[0]);rows.append(row);print(row,flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
