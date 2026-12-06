"""Differential tests for locally balanced NEXT graph edges."""
import argparse,json,os,re,subprocess,tempfile
from pathlib import Path
from compiler_contract import polite
def chain(depth,kind,value=1):
    lines=[f"DO .30 <- #{value}","DO (21000) NEXT","DO READ OUT #42","DO GIVE UP"]
    for i in range(depth):
        lines += [f"({21000+i}) DO ({21001+i}) NEXT","DO RESUME #1"]
    label=21000+depth
    if kind=="return":
        lines += [f"({label}) DO RESUME #1"]
    elif kind=="jump":
        lines += [f"({label}) DO FORGET #1","DO RESUME #1"]
    else:
        lines += [f"({label}) DO (22000) NEXT","DO FORGET #1",
                  "DO READ OUT #17","DO RESUME #1","(22000) DO RESUME .30"]
    return polite(lines+["DO GIVE UP"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("ick","include","lib","syslib","source","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--part",choices=("basic","depth","excluded","leaf"),required=True)
    a=p.parse_args(); rows=[]
    def prog(lines):return polite(lines+["DO GIVE UP"])
    if a.part=="basic":
        cases=[("empty-return",chain(1,"return"),2,b"42\n",None),
               ("direct-jump",chain(1,"jump"),1,b"42\n",None),
               ("branch-one",chain(1,"branch",1),3,b"17\n42\n",None),
               ("branch-two",chain(1,"branch",2),3,b"42\n",None),
               ("branch-three",chain(1,"branch",3),3,b"42\n",None),
               ("branch-zero",chain(1,"branch",0),3,None,b"ICL621I"),
               ("branch-underflow",chain(1,"branch",9),3,None,b"ICL632I")]
    elif a.part=="depth":
        cases=[("return-depth80",chain(79,"return"),2,b"42\n",None),
               ("return-overflow",chain(80,"return"),2,None,b"ICL123I"),
               ("branch-depth80",chain(78,"branch",2),3,b"42\n",None),
               ("branch-overflow",chain(79,"branch",2),3,None,b"ICL123I"),
               ("jump-overflow",chain(80,"jump"),1,None,b"ICL123I")]
    elif a.part=="leaf":
        cases=[("two-callers",prog(["DO .11 <- #42","DO (21000) NEXT","DO READ OUT .12",
                  "DO .11 <- #43","DO (21000) NEXT","DO READ OUT .12","DO GIVE UP",
                  "(21000) DO .12 <- .11","DO RESUME #1"]),4,b"42\n43\n",None),
               ("leaf-underflow",prog(["DO .11 <- #42","DO (22000) NEXT","DO (21000) NEXT",
                   "DO GIVE UP","(22000) DO FORGET #1","(21000) DO .12 <- .11","DO RESUME #1"]),
                   4,None,b"ICL632I")]
    else:
        cases=[
          ("come-from",prog(["DO (21000) NEXT","DO READ OUT #42","DO GIVE UP","(21000) DO RESUME #1","PLEASE COME FROM (21000)"]),0,None,None),
          ("abstain",prog(["DO ABSTAIN FROM (21000)","DO (21000) NEXT","DO READ OUT #42","DO GIVE UP","(21000) DO RESUME #1"]),0,None,None),
          ("bound-condition",prog(["DO .11 <- #2","DO .14 <- .30/.11","DO (21000) NEXT","DO READ OUT #42","DO GIVE UP","(21000) DO (22000) NEXT","DO FORGET #1","DO READ OUT #17","DO GIVE UP","(22000) DO RESUME .30"]),0,b"42\n",None),
          ("backtracking",(a.source/"pit/tests/permute.i").read_text(),0,None,None)]
    with tempfile.TemporaryDirectory(prefix="ick-flow-") as tmp:
        d=Path(tmp);f=d/"program.i"
        for name,t,kind,expected,error in cases:
            f.write_text(t); results=[]
            flags=["-b","-m"] if name=="backtracking" else ["-b","-Of"]
            for extra,disable in (([],False),(["-N"],False),(["-N"],True)):
                env=dict(os.environ,ICKSYSDIR=str(a.syslib.resolve().parent))
                subprocess.run([str(a.ick.resolve()),*flags,*extra,"-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
                c=f.with_suffix(".c");sites=[int(x) for x in re.findall(r"/\* guarded native flow (\d) \*/",c.read_text())]
                exe=d/"program"
                lib="libickmt.a" if name=="backtracking" else "libick.a"
                subprocess.run(["gcc","-O2",*(["-DICK_DISABLE_NATIVE_FLOW"] if disable else []),"-I"+str(a.include.resolve()),str(c),str(a.lib.resolve()/lib),"-o",str(exe)],check=True,capture_output=True,timeout=30)
                q=subprocess.run([str(exe),"+wimpmode"],cwd=d,capture_output=True,timeout=30)
                results.append((q.returncode,q.stdout,q.stderr,sites))
            off,on,fallback=results
            if fallback[:3]!=off[:3]:raise RuntimeError(f"{name}: forced fallback differs")
            if off[:3]!=on[:3] or off[3] or (kind and kind not in on[3]) or (not kind and on[3]) or (expected is not None and (on[0]!=0 or on[1]!=expected)) or (error and error not in on[2]):
                raise RuntimeError(f"{name}: {results!r}")
            if name=="backtracking" and len(on[1].splitlines())!=5040:raise RuntimeError("backtracking")
            row=dict(case=name,sites=on[3],exit=on[0],lines=len(on[1].splitlines()),diagnostic=error.decode() if error else None);print(row,flush=True);rows.append(row)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
