"""Generated INTERCAL tests for snapshot admission and array access."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from compiler_contract import polite
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("tree","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();tree=a.tree.resolve();rows=[]
    def prog(lines):
        lines=lines+["DO GIVE UP"]
        count=max(1,(len(lines)+2)//4)
        return "\n".join(x.replace("DO ","PLEASE DO ",1) if i<count else x for i,x in enumerate(lines))+"\n"
    cases=[
      ("snapshot",prog(["DO ,1 <- #3","DO ,1 SUB #1 <- #7","DO STASH ,1",
        "DO .11 <- ,1 SUB #1","DO ,1 SUB #1 <- #99","DO STASH ,1",
        "DO ,1 <- #2 BY #3","DO ,1 SUB #2 #3 <- #42","DO RETRIEVE ,1",
        "DO READ OUT .11 + ,1 SUB #1","DO RETRIEVE ,1","DO READ OUT ,1 SUB #1"]),
       True,b"7\n99\n7\n",None),
      ("wide",prog(["DO ;1 <- #3","DO ;1 SUB #3 <- #65535$#65535","DO STASH ;1",
        "DO ;1 SUB #3 <- #1","DO RETRIEVE ;1","DO READ OUT ;1 SUB #3"]),
       True,b"4294967295\n",None),
      ("bounds",prog(["DO ,1 <- #3","DO ,1 SUB #1 <- #7","DO .11 <- ,1 SUB #1",
        "DO READ OUT .11"]),True,b"7\n",None),
      ("bad-index",prog(["DO ,1 <- #3","DO .11 <- ,1 SUB #4","DO READ OUT .11"]),
       True,None,b"ICL241I"),
      ("bad-rank",prog(["DO ,1 <- #2 BY #3","DO .11 <- ,1 SUB #1","DO READ OUT .11"]),
       True,None,b"ICL241I"),
      ("ignore",prog(["DO ,1 <- #3","DO ,1 SUB #1 <- #7","DO STASH ,1",
        "DO ,1 SUB #1 <- #99","DO IGNORE ,1","DO RETRIEVE ,1",
        "DO READ OUT ,1 SUB #1","DO REMEMBER ,1"]),False,b"99\n",None),
      ("overload",prog(["DO ,1 <- #3","DO ,1 SUB #1 <- #7","DO .14 <- .13/.12",
        "DO STASH ,1","DO ,1 SUB #1 <- #99","DO RETRIEVE ,1",
        "DO READ OUT ,1 SUB #1"]),False,b"7\n",None),
      ("input",prog(["DO ,1 <- #2","DO ,1 SUB #1 <- #7","DO STASH ,1",
        "DO WRITE IN ,1","DO RETRIEVE ,1","DO READ OUT ,1 SUB #1"]),True,b"7\n",None)]
    # Exercise the upstream backtracking program with actual stashed arrays.
    t=(tree/"pit/tests/permute.i").read_text().replace("DO .1 <- #0","DO ,1 <- #2\n\tDO ,1 SUB #1 <- #7\n\tDO STASH ,1\n\tDO .1 <- #0",1)
    cases.append(("backtracking",t,False,None,None))
    env=dict(os.environ,ICKSYSDIR=str(tree/"pit/lib"),ICKCSKELDIR=str(tree),ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree))
    with tempfile.TemporaryDirectory(prefix="ick-array-codegen-") as tmp:
      d=Path(tmp);f=d/"program.i"
      for name,t,admit,expected,error in cases:
        f.write_text(t);results=[];flags=["-b","-m"] if name=="backtracking" else ["-b","-Of"]
        for extra,disable in (([],False),(["-N"],False),(["-N"],True)):
          subprocess.run([str(tree/"ick"),*flags,*extra,"-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
          c=f.with_suffix(".c");s=c.read_text();exe=d/"program"
          lib="libickmt.a" if name=="backtracking" else "libick.a"
          subprocess.run(["gcc","-O2",*(["-DICK_DISABLE_ARRAY_COW"] if disable else []),"-I"+str(tree),str(c),str(tree/lib),"-o",str(exe)],check=True,capture_output=True,timeout=30)
          q=subprocess.run([str(exe),"+wimpmode"],input=b"AB",cwd=d,capture_output=True,timeout=30)
          results.append((q.returncode,q.stdout,q.stderr,"ick_array_adaptive_enable();" in s,s.count("/* proven array bounds */")))
        off,on,disabled=results
        if off[:3]!=on[:3] or off[:3]!=disabled[:3] or off[3] or on[3]!=admit or (expected is not None and (on[0] or on[1]!=expected)) or (error and error not in on[2]) or (name=="bounds" and not on[4]):
            raise RuntimeError(f"{name}: {results!r}")
        row=dict(case=name,admitted=on[3],proven_reads=on[4],exit=on[0],lines=len(on[1].splitlines()));print(row,flush=True);rows.append(row)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
