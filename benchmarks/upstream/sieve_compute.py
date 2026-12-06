"""Measure identical sieve computation with normal vs checksum-only output."""
import argparse,json,os,statistics,subprocess,tempfile
from pathlib import Path
from compiler_contract import compile_command
from run import ROOT,run,expected
from ick_source import source

def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    tree=a.tree.resolve();oracle=expected("sieve",65536);primes=list(map(int,oracle.splitlines()))
    hashval=0
    for v in primes:hashval=(hashval*1099511628211+v)%2**64
    digest=f"{len(primes)} {sum(primes)} {hashval}\n".encode()
    with tempfile.TemporaryDirectory(prefix="ick-sieve-compute-") as tmp:
        d=Path(tmp);f=d/"sieve.i";f.write_text(source("sieve",65536))
        env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"))
        subprocess.run([str(tree/"ick"),"-b","-OfN","-c",f.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
        wrapper=d/"digest.c";wrapper.write_text("""
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
static uint64_t count,sum,hash;
static void finish(void) { printf("%" PRIu64 " %" PRIu64 " %" PRIu64 "\\n",count,sum,hash); }
void __wrap_ick_pout(unsigned v) { if(!count) atexit(finish); ++count; sum+=v; hash=hash*UINT64_C(1099511628211)+v; }
""")
        compile_command(["gcc","-O2",str(ROOT/"benchmarks/measure.c"),"-o",str(d/"measure")],d)
        modes={}
        for name,flags in (("native",[]),("fusion",["-DICK_EXPERIMENTAL_FUSION"])):
            for output in ("normal","digest"):
                key=name+"-"+output;exe=d/key
                extra=[str(wrapper),"-Wl,--wrap=ick_pout"] if output=="digest" else []
                compile_command(["gcc","-O2",*flags,"-I"+str(tree),str(f.with_suffix(".c")),*extra,str(tree/"libick.a"),"-o",str(exe)],d)
                modes[key]=([str(exe),"+wimpmode"],digest if output=="digest" else oracle)
        baseline=(ROOT/"benchmarks/baseline.c").read_text()
        needle='if (!a[i]) printf("%u\\n", i);'
        assert needle in baseline
        for output,code in (("normal",baseline),("flushed",baseline.replace(needle,'if (!a[i]) { printf("%u\\n", i); fflush(stdout); }')),("digest","extern void __wrap_ick_pout(unsigned);\n"+baseline.replace(needle,'if (!a[i]) __wrap_ick_pout(i);'))):
            key="c-"+output;src=d/(key+".c");exe=d/key;src.write_text(code)
            compile_command(["gcc","-O2",str(src),*([str(wrapper)] if output=="digest" else []),"-o",str(exe)],d)
            modes[key]=([str(exe),"sieve","65536"],digest if output=="digest" else oracle)
        samples={k:[] for k in modes}
        for i in range(7):
            keys=list(modes)
            for k in keys[i%len(keys):]+keys[:i%len(keys)]:
                cmd,want=modes[k];out,s=run(cmd,d,30,d/"measure");assert out==want,(k,out[:100]);samples[k].append(s)
        rows=[dict(mode=k,samples=v,median_cpu_seconds=statistics.median(s["cpu_seconds"] for s in v)) for k,v in samples.items()]
        a.output.write_text(json.dumps(dict(architecture=os.uname().machine,digest=digest.decode(),results=rows),indent=2)+"\n")
        print([(r["mode"],r["median_cpu_seconds"]) for r in rows])
if __name__=="__main__":main()
