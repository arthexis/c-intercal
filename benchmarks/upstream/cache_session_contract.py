"""Independent semantic, invalidation and bounded request controls."""
import argparse,concurrent.futures,json,os,shutil,subprocess,tempfile,threading,time
from pathlib import Path
from cache_session import CompilerSession,FrontendFailure,SessionBusy,ToolchainChanged
from compact_alias_contract import cases
from ick_source import source
def execute(d,r,trace=False):
    p=d/"result";p.write_bytes(r["executable"]);p.chmod(0o700)
    q=subprocess.run([str(p),"+wimpmode",*(["+printflow"] if trace else [])],capture_output=True,timeout=30)
    return q.returncode,q.stdout,q.stderr
def main():
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--case",action="append");p.add_argument("--controls-only",action="store_true");a=p.parse_args()
    tree=a.tree.resolve();rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-session-contract-") as tmp:
        d=Path(tmp)
        with CompilerSession(tree,d/"session",workers=1) as s:
            if not a.controls_only:
                for name,t,eligible,oracle in cases():
                    if a.case and name not in a.case:continue
                    src=t.encode();cold=s.compile(src,reuse=False);prime=s.compile(src);warm=s.compile(src)
                    assert not cold["frontend_hit"] and not prime["frontend_hit"]
                    assert warm["frontend_hit"]==eligible,(name,warm["admitted"])
                    assert cold["stdout"]==warm["stdout"] and cold["stderr"]==warm["stderr"]
                    for trace in (False,True):
                        ref=execute(d,cold,trace)
                        assert execute(d,prime,trace)==execute(d,warm,trace)==ref,name
                        if oracle is not None:assert ref[0]==0 and ref[1]==oracle,name
                        else:assert b"ICL000I" in ref[2],name
                    rows.append(dict(case=name,admitted=eligible,frontend_hit=warm["frontend_hit"],object_hit=warm["object_hit"]))
                    print(rows[-1],flush=True)
            if not a.case:
                src=source("alias",200).encode();other=source("alias",201).encode()
                s.compile(src);r=s.compile(src);assert r["frontend_hit"] and r["object_hit"]
                r=s.compile(other);assert not r["frontend_hit"] and not r["object_hit"] and execute(d,r)[1]==b"201\n"
                r=s.compile(other,level="-O1");assert r["frontend_hit"] and not r["object_hit"] and execute(d,r)[1]==b"201\n"
                rows.append(dict(case="source-and-level-invalidation",passed=True))
                for _ in range(2):
                    try:s.compile(b"DO .1 <- #1\nDO .2 <- #2\nDO .3 <- #3\nDO READ OUT .1\nDO GIVE UP\n")
                    except (FrontendFailure,subprocess.CalledProcessError) as e:
                        assert b"ICL" in e.stderr
                    else:raise AssertionError("invalid accepted")
                bad=b"DO nonsense\n"
                r=s.compile(bad);r2=s.compile(bad)
                assert not r2["frontend_hit"] and execute(d,r)==execute(d,r2)
                assert b"ICL" in execute(d,r)[2]
                try:CompilerSession(tree,d/"session",workers=1)
                except SessionBusy:pass
                else:raise AssertionError("duplicate session admitted")
                rows.append(dict(case="invalid-source-and-exclusive-root",passed=True))
        if not a.case:
            with CompilerSession(tree,d/"session",workers=1) as s:
                r=s.compile(other);assert r["frontend_hit"] and r["object_hit"]
            rows.append(dict(case="reopened-session",passed=True))
            controls(tree,d,rows)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
def controls(tree,d,rows):
    with CompilerSession(tree,d/"atomic",workers=1) as s:
        db=s.cache.db
        src=source("alias",200).encode()
        slot=s.root/"slot-0"
        def clean():
            assert not db.in_transaction
            assert not db.execute("SELECT count(*) FROM objects").fetchone()[0]
            assert not db.execute("SELECT tick FROM clock").fetchone()[0]
            assert not list(slot.iterdir())
        # Force the real linker to fail after compiling a cacheable object.
        call=s.cache.call
        def missing_library(args,*rest,**kw):
            if str(tree/"libick.a") in args:
                args=[str(d/"missing.a") if a==str(tree/"libick.a") else a for a in args]
            return call(args,*rest,**kw)
        s.cache.call=missing_library
        try:s.compile(src)
        except subprocess.CalledProcessError as exc:assert b"missing.a" in exc.stderr
        else:raise AssertionError("missing library linked")
        finally:s.cache.call=call
        clean()
        # Fail the second insertion. The first artifact and clock must roll back.
        db.execute("""CREATE TEMP TRIGGER abort_pair BEFORE INSERT ON objects
                      WHEN (SELECT count(*) FROM objects)=1
                      BEGIN SELECT RAISE(ABORT,'second insert'); END""")
        r=s.compile(src)
        assert r["admitted"] and execute(d,r)[1]==b"200\n"
        clean()
        db.execute("DROP TRIGGER abort_pair")
        prime=s.compile(src)
        assert not prime["frontend_hit"] and not prime["object_hit"]
        warm=s.compile(src)
        assert warm["frontend_hit"] and warm["object_hit"]
        assert execute(d,r)==execute(d,prime)==execute(d,warm)
        assert not list(slot.iterdir())
        rows.append(dict(case="link-failure-and-pair-rollback",passed=True))
    # Deterministic admission controls with a barrier, not a timing race.
    with CompilerSession(tree,d/"parallel",workers=2) as s:
        original=s._build;entered=threading.Barrier(3);release=threading.Event()
        def held(*args):
            entered.wait(timeout=10)
            assert release.wait(10)
            return original(*args)
        s._build=held
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(s.compile,source("alias",n).encode()) for n in (30,31)]
            try:
                entered.wait(timeout=10)
                try:s.compile(source("alias",32).encode(),wait=0)
                except SessionBusy:pass
                else:raise AssertionError("extra slot admitted")
                try:s.close()
                except SessionBusy:pass
                else:raise AssertionError("closed active session")
            finally:release.set()
            for i,j in enumerate(jobs):assert execute(d,j.result())[1]==f"{30+i}\n".encode()
        rows.append(dict(case="parallel-slot-isolation-and-backpressure",passed=True))
    # All mutations confined to a disposable compiler tree.
    copy=d/"tree";(copy/"pit/lib").mkdir(parents=True)
    for name in ("ick","ick-wrap.c","libick.a","coopt.sh","pit/lib/syslib.i","pit/lib/floatlib.i"):
        if (tree/name).is_file():shutil.copy2(tree/name,copy/name)
    for p in tree.glob("*.h"):(copy/p.name).symlink_to(p)
    src=source("alias",200).encode();skel=copy/"ick-wrap.c"
    with CompilerSession(copy,d/"mutated",workers=1) as s:
        assert not s.compile(src)["frontend_hit"]
        assert s.compile(src)["frontend_hit"]
        st=skel.stat()
        # Change content without changing length, then restore mtime.
        # ctime/inode identity must invalidate even with equal size/mtime.
        old=skel.read_bytes()
        new=old.replace(b"INTERCAL",b"intercal",1)
        assert new!=old and len(new)==len(old)
        skel.write_bytes(new)
        os.utime(skel,ns=(st.st_atime_ns,st.st_mtime_ns))
        try:s.compile(src)
        except ToolchainChanged:pass
        else:raise AssertionError("changed skeleton reused")
    with CompilerSession(copy,d/"mutated",workers=1) as s:
        r=s.compile(src);assert not r["frontend_hit"] and not r["object_hit"]
        assert execute(d,r)[1]==b"200\n"
        assert s.compile(src)["frontend_hit"]
        old=copy/"ick";replacement=copy/"ick.new";shutil.copy2(old,replacement);os.replace(replacement,old)
        try:s.compile(src)
        except ToolchainChanged:pass
        else:raise AssertionError("compiler replacement undetected")
    rows.append(dict(case="skeleton-content-and-compiler-replacement",passed=True))
    with CompilerSession(copy,d/"mutated",workers=1) as s:
        with (copy/"pit/lib/syslib.i").open("ab") as f:f.write(b"\n")
        try:s.compile(src)
        except ToolchainChanged:pass
        else:raise AssertionError("syslib change undetected")
    with CompilerSession(copy,d/"mutated",workers=1) as s:
        r=s.compile(src);assert not r["admitted"] and not r["frontend_hit"]
        r=s.compile(src);assert not r["frontend_hit"] and execute(d,r)[1]==b"200\n"
    rows.append(dict(case="changed-canonical-library-exclusion",passed=True))
if __name__=="__main__":main()
