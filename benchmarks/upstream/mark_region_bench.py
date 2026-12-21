"""Reproducible startup-free marking/scan ablation with an ordered oracle."""
import argparse
import json
import math
import os
from pathlib import Path
import platform
import random
import re
import statistics
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run import compile_command
from ick_source import source


def generate(N, BATCHES, odd=True):
    lines=source("sieve",N).replace("PLEASE DO ","DO ").splitlines()
    assert lines.pop(0)==f"DO ,1 <- #{N-1}"
    cond=next(x for x in lines if x.startswith("DO .30 <-"))
    if odd:
        edge=math.isqrt(N-1)+1
        lines[lines.index(f"DO .2 <- #{edge}")]=f"DO .2 <- #{edge|1}"
        square=lines.index("DO (1030) NEXT")
        lines[square+2:square+2]=["DO .1 <- .11","DO .2 <- .11","DO (1009) NEXT","DO .13 <- .3"]
        m=lines.index("DO ,1 SUB .12 <- #1")
        lines[m+2]="DO .2 <- .13"
        for i,line in enumerate(lines):
            if line=="DO (1000) NEXT":
                lines[i-1]="DO .2 <- #2"
                lines[i]="DO (1009) NEXT"
            if line=="DO .11 <- #2":
                lines[i]="DO .11 <- #3"
        scan=max(i for i,x in enumerate(lines) if x=="DO .11 <- #3")
        lines.insert(scan,"DO READ OUT #2")
    init=[f"DO ,1 <- #{N-1}",f"DO .23 <- #{N-1}","DO (42000) NEXT",
        "(42000) DO FORGET #1","DO ,1 SUB .23 <- #0","DO .1 <- .23","DO .2 <- #1",
        "DO (1010) NEXT","DO .23 <- .3",cond.replace(".14",".23"),
        "DO (42001) NEXT","DO (42000) NEXT","(42001) DO (42002) NEXT",
        "DO FORGET #1","DO (42003) NEXT","(42002) DO RESUME .30",
        "(42003) DO FORGET #1","DO STASH ,1"]
    lines[:0]=init+[f"DO .22 <- #{BATCHES}","DO (41000) NEXT","(41000) DO FORGET #1","DO RETRIEVE ,1","DO STASH ,1"]
    assert lines[-1]=="DO GIVE UP"
    lines[-1:]=["DO .1 <- .22","DO .2 <- #1","DO (1010) NEXT","DO .22 <- .3",cond.replace(".14",".22"),
      "DO (41001) NEXT","DO (41000) NEXT",
      "(41001) DO (41002) NEXT","DO FORGET #1","DO GIVE UP","(41002) DO RESUME .30"]
    return "\n".join(l.replace('DO ','PLEASE DO ',1) if i%4==0 else l for i,l in enumerate(lines))+"\n"


MEASURE = r"""
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <inttypes.h>
#include <stdlib.h>
#include <time.h>
static uint64_t count, sum, digest;
static struct timespec start;
static void finish(void) {
    struct timespec end;
    clock_gettime(CLOCK_MONOTONIC,&end);
    double elapsed=(end.tv_sec-start.tv_sec)*1000.0+(end.tv_nsec-start.tv_nsec)/1000000.0;
    printf("%" PRIu64 " %" PRIu64 " %" PRIu64 " %.6f\n", count,sum,digest,elapsed);
}
void mark_start(void) {
    clock_gettime(CLOCK_MONOTONIC,&start);
    atexit(finish);
}
void __wrap_ick_pout(unsigned p) {
    ++count; sum+=p; digest=digest*UINT64_C(1099511628211)+p;
}
"""
C_SOURCE = r"""
#include <stdint.h>
#include <string.h>
void __wrap_ick_pout(unsigned);
void mark_start(void);
#define LIMIT 4096
#define BATCHES 512
#ifndef ODD
#define ODD 0
#endif
int main(void) {
  uint16_t arr[LIMIT];
  mark_start();
  for(unsigned r=0;r<BATCHES;++r){
    memset(arr,0,sizeof arr);
    for(unsigned p=ODD?3:2;p*p<LIMIT;p+=ODD?2:1)
      if(!arr[p])
        for(unsigned m=p*p;m<LIMIT;m+=ODD?2*p:p) arr[m]=1;
    if(ODD)__wrap_ick_pout(2);
    for(unsigned p=ODD?3:2;p<LIMIT;p+=ODD?2:1) if(!arr[p]) __wrap_ick_pout(p);
  }
  return 0;
}
"""


def bench(tree,d,n,samples,batches):
    env=dict(os.environ, ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree),
             ICKLIBDIR=str(tree), ICKSYSDIR=str(tree/"pit/lib"))
    for key in ("ICK_EXPERIMENTAL_MARK_LOOP", "ICK_EXPERIMENTAL_SCAN_LOOP"):
        env.pop(key,None)
    (d/"measure.c").write_text(MEASURE)
    (d/"c-sieve.c").write_text(C_SOURCE.replace("LIMIT 4096",f"LIMIT {n}")
                                     .replace("BATCHES 512",f"BATCHES {batches}"))
    compile_command(["gcc","-O3","-DODD=1","c-sieve.c","measure.c","-o","c"],d)
    (d/"sieve.i").write_text(generate(n,batches))
    modes={"off":(),"scan":("SCAN",),"mark":("MARK",),"both":("SCAN","MARK")}
    for mode, switches in modes.items():
        flags={**env,**{f"ICK_EXPERIMENTAL_{s}_LOOP":"1" for s in switches}}
        subprocess.run([str(tree/"ick"),"-b","-OfN","-c","sieve.i"],cwd=d,env=flags,
                       check=True,capture_output=True,timeout=30)
        f=d/"sieve.c"; c=f.read_text()
        for s,name in (("SCAN","scan"),("MARK","marking")):
            assert (f"/* proved flat array {name} */" in c)==(s in switches),(n,mode)
        markers=re.findall(rf"/\* (?:PLEASE )?DO \.22 <- #{batches} \*/",c)
        assert len(markers)==1
        c=c.replace(markers[0],"{ extern void mark_start(void); mark_start(); }\n"+markers[0],1)
        f.write_text(c)
        compile_command(["gcc","-O3",f"-I{tree}","sieve.c","measure.c",
                         str(tree/"libick.a"),"-Wl,--wrap=ick_pout","-o",mode],d)
    primes=[v for v in range(2,n) if all(v%d for d in range(2,math.isqrt(v)+1))]
    count=len(primes)*batches
    total=sum(primes)*batches
    checksum=0
    for _ in range(batches):
        for p in primes:
            checksum=(checksum*1099511628211+p)%2**64
    values={k:[] for k in [*modes,"c"]}
    order=list(values)
    rng=random.Random(135)
    for i in range(4+samples):
        rng.shuffle(order)
        for mode in order:
            p=subprocess.run([str(d/mode),"+wimpmode"],cwd=d,check=True,timeout=10,
                             stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            fields=p.stdout.split()
            assert len(fields)==4 and list(map(int,fields[:3]))==[count,total,checksum],(n,mode,fields)
            if i>=4:values[mode].append(float(fields[3]))
    return dict(limit_exclusive=n,batches=batches,count=count,sum=total,ordered_checksum=checksum,
                samples_ms=values,median_ms={k:statistics.median(v) for k,v in values.items()})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tree",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--limit",type=int,action="append")
    ap.add_argument("--samples",type=int,default=11)
    ap.add_argument("--batches",type=int,default=512)
    a=ap.parse_args()
    limits=a.limit or [1024,4096,8192]
    if not all(64<=n<=8192 and not n&(n-1) for n in limits):
        ap.error("limits must be powers of two between 64 and 8192")
    if not 1<=a.samples<=41 or not 1<=a.batches<=2048:
        ap.error("invalid sample or batch count")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-mark-bench-") as td:
        for n in limits:
            rows.append(bench(a.tree.resolve(),Path(td),n,a.samples,a.batches))
            print(n,rows[-1]["median_ms"],flush=True)
    a.output.write_text(json.dumps(dict(platform=platform.platform(),warmups=4,results=rows),indent=2)+"\n")


if __name__=="__main__":
    main()
