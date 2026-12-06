"""Constant SELECT emission and side effect/diagnostic regression."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from compiler_contract import polite

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('ick','include','lib','syslib','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    base=['DO .1 <- #1','DO .2 <- #2','DO (1009) NEXT','DO .19 <- .18/.17']
    cases=[
      ('constant-masks',base+['DO .11 <- #43690']+
       [f'DO .{20+i} <- .11~#{mask}' for i,mask in enumerate((0,1,255,65280,65535,21845))]+
       ['DO READ OUT .20 + .21 + .22 + .23 + .24 + .25'],True,b'0\n0\n170\n170\n43690\n0\n'),
      ('binding-under-zero',base+['DO .11 <- #10','DO .12 <- #20',"DO .14 <- '.12/.11'~#0",'DO .12 <- #42','DO READ OUT .11 + .12 + .14'],True,b'42\n42\n0\n'),
      ('mingle-under-zero',base+['DO :11 <- #65535$#65535',"DO :12 <- ':11$#1'~#0",'DO READ OUT :12'],True,None),
      ('constant-mingle',base+['DO .11 <- #3','DO :12 <- .11$#5','DO :13 <- #5$.11','DO READ OUT :12 + :13'],False,b'27\n39\n'),
      ('dynamic-mask',base+['DO .11 <- #43690','DO .12 <- #255','DO .13 <- .11~.12','DO READ OUT .13'],False,b'170\n')
    ]
    rows=[]
    with tempfile.TemporaryDirectory(prefix='ick-bitwise-') as tmp:
      d=Path(tmp);path=d/'program.i'
      for name,lines,has_sites,expect in cases:
        path.write_text(polite(lines+['DO GIVE UP']))
        outputs=[]
        for flag in ('-Of','-OfN'):
          env=dict(os.environ,ICKSYSDIR=str(a.syslib.resolve().parent))
          subprocess.run([str(a.ick.resolve()),'-b',flag,'-c',path.name],cwd=d,env=env,check=True,capture_output=True,timeout=30)
          c=path.with_suffix('.c');sites=c.read_text().count('/* constant SELECT */')
          # The library itself can contain constant masks; compare count
          # for native mode but require a site in the actual user code.
          user=c.read_text().split('L1000:')[0]
          user_sites=user.count('/* constant SELECT */')
          mingle_sites=user.count('/* constant MINGLE */')
          exe=d/'program'
          subprocess.run(['gcc','-O2','-I'+str(a.include.resolve()),str(c),str(a.lib.resolve()/'libick.a'),'-o',str(exe)],check=True,capture_output=True,timeout=30)
          q=subprocess.run([str(exe),'+wimpmode'],cwd=d,capture_output=True,timeout=30)
          outputs.append((q.returncode,q.stdout,q.stderr,sites,user_sites,mingle_sites))
        off,on=outputs
        if off[:3]!=on[:3] or off[3] or (expect is not None and (on[0]!=0 or on[1]!=expect)) or (bool(on[4]) != has_sites) or (name=="constant-mingle" and on[5]!=2) or (name=="mingle-under-zero" and (not on[5] or b"ICL533I" not in on[2])):
          raise RuntimeError(f'{name}: {outputs!r}')
        row=dict(case=name,sites=on[3],user_sites=on[4],mingle_sites=on[5],exit=on[0],stdout=on[1].decode(),stderr=on[2].decode());print(row,flush=True);rows.append(row)
    a.output.write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
