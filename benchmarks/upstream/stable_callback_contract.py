"""Check exact C determinism and bijective callback identity preservation."""
import argparse,json,os,re,subprocess,tempfile
from pathlib import Path
from compact_alias_contract import cases
from shared_guard_contract import normalize

def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--sanitized",type=Path);a=p.parse_args()
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-stable-callbacks-") as tmp:
        d=Path(tmp);f=d/"program.i";c=f.with_suffix(".c")
        for name,t,eligible,_ in cases():
            f.write_text(t)
            for compact in ("0","1"):
                env=dict(os.environ,ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree),ICKSYSDIR=str(tree/"pit/lib"),ICK_EXPERIMENTAL_COMPACT_SYSLIB=compact,ICK_EXPERIMENTAL_COMPACT_ALIASES="1",ASAN_OPTIONS="detect_leaks=0:halt_on_error=1",UBSAN_OPTIONS="halt_on_error=1")
                def gen(stable,compiler):
                    c.unlink(missing_ok=True)
                    subprocess.run([str(compiler),"-b","-OfN","-c",f.name],cwd=d,env=dict(env,ICK_EXPERIMENTAL_STABLE_CALLBACKS=stable),check=True,capture_output=True,timeout=30)
                    return c.read_bytes()
                legacy=gen("0",tree/"ick");samples=[gen("1",tree/"ick") for _ in range(4)]
                assert all(normalize(v)==normalize(legacy) for v in samples),(name,compact)
                if eligible:
                    assert all(v==samples[0] for v in samples),(name,compact)
                    g=re.findall(rb"ick_type32 ick_og([0-9a-f]+)\(ick_type32\);",samples[0])
                    s=re.findall(rb"void ick_os([0-9a-f]+)\(ick_type32, void\(\*\)\(\)\);",samples[0])
                    assert g==s and len(set(g))==len(g) and [int(v,16) for v in g]==list(range(1,len(g)+1)),(name,g,s)
                    if a.sanitized:
                        san=gen("1",a.sanitized.resolve()/"ick")
                        assert san.split(b"\n",1)[1]==samples[0].split(b"\n",1)[1],name
                rows.append(dict(case=name,compact=compact=="1",stable_admitted=eligible,exact_repeats=4 if eligible else 0,bytes=len(samples[0])))
                print(rows[-1],flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
