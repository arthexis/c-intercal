"""Verified gprof call counts and coarse samples, not uninstrumented timings."""
import argparse,json,os,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ick_source import source
from run import ROOT,compile_command,expected
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--case",action="append")
    a=p.parse_args();tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-profile-") as tmp:
        d=Path(tmp);objects=[]
        for f in ("cesspool","fiddle"):
            obj=d/(f+".o")
            compile_command(["gcc","-O2","-pg","-fcommon","-DHAVE_CONFIG_H","-DICK_HAVE_STDINT_H=1","-I"+str(tree),"-I"+str(tree/"src"),"-c",str(tree/"src"/(f+".c")),"-o",str(obj)],d)
            objects.append(str(obj))
        env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKCSKELDIR=str(tree),ICKLIBDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
        for case in a.case or ("arithmetic","control","alias","arrays","stash","sieve"):
            count=65536 if case=="sieve" else 5000000
            text=source(case,count) if case=="sieve" else source(case,20000,batches=250)
            oracle=(b"0\n" if case=="control" else f"{(20000*20001//2*250)&65535}\n".encode() if case=="arrays" else expected(case,count))
            f=d/(case+".i");f.write_text(text)
            subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,timeout=30)
            exe=d/case;c=f.with_suffix(".c")
            compile_command(["gcc","-O2","-pg","-I"+str(tree),str(c),*objects,str(tree/"libick.a"),"-o",str(exe)],d)
            (d/"gmon.out").unlink(missing_ok=True)
            q=subprocess.run([str(exe),"+wimpmode"],cwd=d,capture_output=True,check=True,timeout=30)
            assert q.stdout==oracle
            profile=subprocess.check_output(["gprof","-b",str(exe),str(d/"gmon.out")],cwd=d,text=True,timeout=30)
            rows.append(dict(case=case,iterations=count,profile=profile,sites={k:c.read_text().count(k) for k in ("guarded native syslib","guarded native flow","proved plain scalar transfer","proved scalar nonzero","proved snapshot-free")}))
            print(case,profile.split("Call graph")[0][:1200],flush=True)
    a.output.write_text(json.dumps(dict(architecture=os.uname().machine,revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),results=rows),indent=2)+"\n")
if __name__=="__main__":main()
