"""Persistent cache controls, isolated multi-process writers and crash rollback."""
import concurrent.futures,json,os,sqlite3,subprocess,tempfile
from pathlib import Path
from persistent_cache import PersistentCache
def worker(args):
    d,i=args;d=Path(d);cache=PersistentCache(d/"cache",limit=2)
    hit,_=cache.build(d,d/"main.c",d,d/"lib.o",d/f"exe-{i}")
    result=subprocess.run([str(d/f"exe-{i}")]).returncode
    cache.close();return hit,result
def main():
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-persistent-contract-") as tmp:
        d=Path(tmp);src=d/"main.c";h=d/"value.h";lib=d/"lib.o";exe=d/"exe"
        src.write_text('#include "value.h"\nextern int extra(void);\nint main(void){return VALUE+extra();}\n')
        h.write_text("#define VALUE 3\n")
        def open_cache():return PersistentCache(d/"cache",limit=2)
        cache=open_cache()
        def make_lib(n):
            cache.call(["-x","c","-c","-","-o",str(lib)],d,f"int extra(void){{return {n};}}".encode())
        def check(name,hit,val,level="-Og"):
            a,_=cache.build(d,src,d,lib,exe,level)
            assert a==hit and subprocess.run([str(exe)]).returncode==val,(name,a)
            rows.append(dict(case=name,hit=a))
        make_lib(4);check("cold",False,7);fp=cache.identity;cache.close()
        cache=open_cache();assert cache.identity==fp;check("reopen",True,7)
        make_lib(5);check("fresh-link",True,8)
        h.write_text("#define VALUE 7\n");check("header",False,12);check("flags",False,12,"-O1")
        h.write_text("#define VALUE 3\n");check("eviction",False,8)
        cache.db.execute("UPDATE objects SET data=x'00'")
        check("corrupt",False,8);check("repair",True,8)
        cache.db.execute("UPDATE objects SET data=NULL")
        check("null-payload",False,8)
        assert not cache.db.in_transaction
        check("null-repair",True,8)
        cache.identity="changed-fingerprint";check("fingerprint-key-change",False,8);cache.identity=fp
        cache.db.execute("DELETE FROM objects")
        cache.close()
        with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
            r=list(pool.map(worker,[(str(d),i) for i in range(8)]))
        assert all(val==8 for _,val in r) and any(hit for hit,_ in r),r
        rows.append(dict(case="concurrent-processes",results=r))
        cache=open_cache();check("after-concurrent",True,8)
        # A separate writer exits inside an uncommitted transaction.
        q=subprocess.run(["python3","-c","import sqlite3,os,sys;c=sqlite3.connect(sys.argv[1]);c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM objects');os._exit(17)",str(d/"cache/objects.sqlite")])
        assert q.returncode==17
        check("crash-rollback",True,8)
        n,size=cache.db.execute("SELECT count(*),coalesce(sum(length(data)),0) FROM objects").fetchone()
        assert n<=2 and size<=cache.max_bytes
        cache.max_bytes=1;cache.publish("oversized",b"xx")
        assert cache.lookup("oversized") is None
        rows.append(dict(case="oversize-rejected"))
        src.write_text("int main(void){return 1/0;}\n")
        for _ in range(2):
            hit,diag=cache.build(d,src,d,lib,exe)
            assert not hit and b"warning:" in diag
        rows.append(dict(case="warnings"))
        src.write_text("#error intentional\n")
        try:cache.build(d,src,d,lib,exe)
        except subprocess.CalledProcessError:assert not exe.exists()
        else:raise AssertionError("accepted invalid input")
        rows.append(dict(case="failed-preprocess"))
        cache.close()
    print(json.dumps(rows,indent=2))
if __name__=="__main__":main()
