"""Check compact canonical emission against complete original fallback paths."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from compiler_contract import deep_program
from expanded_contract import LABELS,fixture
from run import compile_command,expected
from ick_source import source
def fixtures(tree):
    for label in LABELS:
        mask=4294967295 if label>=1500 else 65535
        yield str(label),*fixture(label,[(0,0),(42,13),(mask,0),(0,mask),(mask,1),(1,mask)]),True,True,["-b","-OfN"],"libick.a",None
    for name in ("overflow","multiply-overflow"):
        t=(Path(__file__).with_name("arithmetic-fixtures")/(name+".i")).read_text()
        yield name,t,None,True,True,["-b","-OfN"],"libick.a",b"ICL000I"
    yield "depth80",deep_program(80),None,True,True,["-b","-OfN"],"libick.a",b"ICL123I"
    yield "sieve-small",source("sieve",256),expected("sieve",256),True,True,["-b","-OfN"],"libick.a",None
    yield "sieve-full",source("sieve",65536),expected("sieve",65536),True,False,["-b","-OfN"],"libick.a",None
    t=source("arithmetic",20)
    yield "no-native",t,b"60\n",False,True,["-b","-Of"],"libick.a",None
    yield "trace-excluded",t,b"60\n",False,True,["-b","-OfN","-w"],"libick.a",None
    yield "custom-library",t,b"60\n",False,True,["-b","-OfN"],"libick.a",None
    yield "alias",source("alias",20),b"20\n",False,True,["-b","-OfN"],"libick.a",None
    yield "backtracking",(tree/"pit/tests/permute.i").read_text(),None,False,False,["-b","-m","-N"],"libickmt.a",None
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");a=p.parse_args()
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-compact-") as tmp:
        root=Path(tmp);custom=root/"custom";custom.mkdir();(custom/"syslib.i").write_bytes((tree/"pit/lib/syslib.i").read_bytes()+b"\n")
        for name,t,oracle,admit,force,opts,lib,error in fixtures(tree):
            if a.case and name not in a.case:continue
            d=root/name;d.mkdir();f=d/"program.i";f.write_text(t)
            env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(custom if name=="custom-library" else tree/"pit/lib"))
            sizes=[];result={}
            for mode in ("full","compact"):
                env["ICK_EXPERIMENTAL_COMPACT_SYSLIB"]="1" if mode=="compact" else "0"
                c=f.with_suffix(".c");c.unlink(missing_ok=True)
                subprocess.run([str(tree/"ick"),*opts,"-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
                sizes.append(c.stat().st_size)
                marker="experimental compact canonical syslib" in c.read_text()
                assert marker==(mode=="compact" and admit),(name,mode,marker)
                for variant,flags in (("native",[]),("fusion",["-DICK_EXPERIMENTAL_FUSION"]),("legacy",["-DICK_DISABLE_NATIVE_FLOW","-DICK_DISABLE_INDUCTION","-DICK_DISABLE_SCALAR_DATAFLOW"])):
                    if variant=="legacy" and not force:continue
                    exe=d/(mode+"-"+variant)
                    compile_command(["gcc","-O1",*flags,"-I"+str(tree),str(c),str(tree/lib),"-o",str(exe)],d)
                    for trace in ([False,True] if force else [False]):
                        q=subprocess.run([str(exe),"+wimpmode",*(["+printflow"] if trace else [])],cwd=d,capture_output=True,timeout=30)
                        key=(variant,trace)
                        actual=(q.returncode,q.stdout,q.stderr)
                        if mode=="full":result[key]=actual
                        else:assert result[key]==actual,(name,key,result[key],actual)
                        if oracle is not None:assert q.returncode==0 and q.stdout==oracle,(name,key,actual)
                        if error:assert error in q.stderr,(name,key,actual)
            if admit:assert sizes[1]<sizes[0],(name,sizes)
            if name=="backtracking":assert len(result[("native",False)][1].splitlines())==5040
            rows.append(dict(case=name,full_bytes=sizes[0],compact_bytes=sizes[1],modes=len(result),admitted=admit));print(rows[-1],flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
