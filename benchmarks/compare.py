"""Compare pristine compiler/runtime, candidate default and -N, C and Python."""
import argparse, hashlib, json, os, statistics, subprocess, sys, tempfile
from pathlib import Path
from ick_source import source
from run import ROOT, compile_command, run, expected

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock',type=Path,required=True)
    p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--case',choices=('arithmetic','stash','alias','sieve','control','arrays'),required=True)
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not 1<=a.repeats<=9: p.error('repeats must be 1..9')
    count=65536 if a.case=='sieve' else 500000
    oracle= b'0\n' if a.case=='control' else (f'{(20000*20001//2*25)&65535}\n'.encode() if a.case=='arrays' else expected(a.case,count))
    text=source('sieve',count) if a.case=='sieve' else source(a.case,20000,batches=25)
    report=dict(case=a.case,iterations=count,platform=os.uname().machine,
                load_average=os.getloadavg(),repeats=a.repeats,results=[],
                revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip())
    with tempfile.TemporaryDirectory(prefix='ick-compare-') as tmp:
        d=Path(tmp)
        measure=d/'measure'; baseline=d/'baseline'
        for name,exe in [('measure',measure),('baseline',baseline)]:
            compile_command(['gcc','-O2',str(ROOT/'benchmarks'/f'{name}.c'),'-o',str(exe)],d)
        commands={'c':[str(baseline),a.case,str(count)],
                  'cpython':[sys.executable,str(ROOT/'benchmarks/baseline.py'),a.case,str(count)]}
        for name,tree,flags in [('stock',a.stock,[]),('candidate',a.candidate,[]),('native',a.candidate,['-N'])]:
            tree=tree.resolve(); path=d/(name+'.i');path.write_text(text)
            env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKCSKELDIR=str(tree),ICKLIBDIR=str(tree),ICKSYSDIR=str(tree/'pit/lib'))
            subprocess.run([str(tree/'ick'),'-b','-Of',*flags,'-c',path.name],cwd=d,env=env,check=True,timeout=30)
            c=path.with_suffix('.c')
            sites=c.read_text().count('/* guarded native syslib ')
            if bool(sites)!=(name=='native'): raise RuntimeError('incorrect eligibility')
            report[name+'_sites']=sites
            report[name+'_sha256']=hashlib.sha256((tree/'ick').read_bytes()).hexdigest()
            exe=path.with_suffix('')
            compile_command(['gcc','-O2','-I'+str(tree),str(c),str(tree/'libick.a'),'-o',str(exe)],d)
            commands[name]=[str(exe),'+wimpmode']
            if name=='native':
                alt=d/'dataflow-disabled'
                compile_command(['gcc','-O2','-DICK_DISABLE_SCALAR_DATAFLOW','-I'+str(tree),str(c),str(tree/'libick.a'),'-o',str(alt)],d)
                commands['dataflow-disabled']=[str(alt),'+wimpmode']
            if name=='native':
                alt=d/'snapshot-loop-disabled'
                compile_command(['gcc','-O2','-DICK_DISABLE_LOCAL_SNAPSHOT','-DICK_DISABLE_INLINE_ARRAY','-DICK_DISABLE_LOOP_BOUNDS','-I'+str(tree),str(c),str(tree/'libick.a'),'-o',str(alt)],d)
                commands['snapshot-loop-disabled']=[str(alt),'+wimpmode']
            if name=='native':
                alt=d/'induction-disabled'
                compile_command(['gcc','-O2','-DICK_DISABLE_INDUCTION','-I'+str(tree),str(c),str(tree/'libick.a'),'-o',str(alt)],d)
                commands['induction-disabled']=[str(alt),'+wimpmode']
                report['induction_sites']={k:c.read_text().count(k) for k in ('ICK_SHALLOW(ick_nextindex','proved binary branch','proved affine induction bounds','proved induction overflow range','proved fixed shape','proved dead scalar store')}
            if name=='native':
                alt=d/'fusion'
                compile_command(['gcc','-O2','-DICK_EXPERIMENTAL_FUSION','-I'+str(tree),str(c),str(tree/'libick.a'),'-o',str(alt)],d)
                commands['fusion']=[str(alt),'+wimpmode']
                report['fusion_sites']=c.read_text().count('experimental fused arithmetic block')
                if a.case=='alias' and report['fusion_sites']:
                    raise RuntimeError('overloaded negative control admitted')
                if a.case in ('arithmetic','arrays','sieve') and not report['fusion_sites']:
                    raise RuntimeError('fusion workload has no admitted sites')
            if name=='native' and a.case in ('arrays','sieve'):
                assert 'proved snapshot-free' in c.read_text()
                alt=d/'unique-disabled'
                compile_command(['gcc','-O2','-DICK_DISABLE_UNIQUE_ARRAY','-I'+str(tree),str(c),str(tree/'libick.a'),'-o',str(alt)],d)
                commands['unique-disabled']=[str(alt),'+wimpmode']
        rows={k:[] for k in commands}
        for i in range(a.repeats):
            keys=list(commands); k=i%len(keys)
            for name in keys[k:]+keys[:k]:
                out,s=run(commands[name],d,30,measure)
                if out!=oracle: raise RuntimeError(f'{name} oracle mismatch')
                rows[name].append(s)
        for name,samples in rows.items():
            row=dict(mode=name,samples=samples,median_cpu_seconds=statistics.median(s['cpu_seconds'] for s in samples),
                     median_wall_ns=statistics.median(s['wall_ns'] for s in samples),median_rss_kib=statistics.median(s['max_rss_kib'] for s in samples))
            report['results'].append(row);print(name,row['median_cpu_seconds'],flush=True)
    a.output.write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
