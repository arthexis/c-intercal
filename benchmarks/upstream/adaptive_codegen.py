"""Isolate snapshot policy in the existing 500k small-array benchmark."""
import argparse,json,os,statistics,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ick_source import source
from run import ROOT,compile_command,run,expected
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-adaptive-") as tmp:
        d=Path(tmp);(d/"stash.i").write_text(source("stash",20000,batches=25))
        env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
        subprocess.run([str(tree/"ick"),"-b","-OfN","-c","stash.i"],cwd=d,env=env,check=True,timeout=30)
        c=(d/"stash.c").read_text();assert "ick_array_adaptive_enable();" in c
        assert "all array shapes below page threshold" in c and "ICK_SMALL_ARRAY_ACCESS(" in c
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        for name,flags,content in [("eager",["-DICK_DISABLE_ARRAY_COW"],c),("cow",[],c.replace("ick_array_adaptive_enable();","ick_array_cow_enable();")),("adaptive",[],c),("auto",["-DICK_AUTO_ARRAY_STORAGE"],c),("auto-unproved",["-DICK_AUTO_ARRAY_STORAGE","-DICK_DISABLE_LOCALITY_PROOF"],c)]:
            f=d/(name+".c");f.write_text(content)
            compile_command(["gcc","-O2","-DICK_DISABLE_LOCAL_SNAPSHOT",*flags,"-I"+str(tree),str(f),str(tree/"libick.a"),"-o",str(d/name)],d)
            samples=[]
            for i in range(3):
                out,s=run([str(d/name),"+wimpmode"],d,30,d/"measure");assert out==expected("stash",500000);samples.append(s)
            row=dict(mode=name,samples=samples,median_cpu_seconds=statistics.median(s["cpu_seconds"] for s in samples),median_rss_kib=statistics.median(s["max_rss_kib"] for s in samples));print(row,flush=True);rows.append(row)
        # Identical executable bytes establish no additional executed auto code
        # for this proved-small workload (compiler input filenames can affect build-id).
        subprocess.check_call(["objcopy","-O","binary","--only-section=.text",str(d/"adaptive"),str(d/"adaptive.text")])
        subprocess.check_call(["objcopy","-O","binary","--only-section=.text",str(d/"auto"),str(d/"auto.text")])
        identical=(d/"adaptive.text").read_bytes()==(d/"auto.text").read_bytes()
        assert identical, "proved-small automatic mode changed machine code"
    a.output.write_text(json.dumps(dict(identical_adaptive_auto_text=identical,architecture=os.uname().machine,iterations=500000,elements=256,results=rows),indent=2)+"\n")
if __name__=="__main__":main()
