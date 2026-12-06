"""Independent object-cache misses, integrity, warnings and fresh linking."""
import json,subprocess,tempfile
from pathlib import Path
from object_cache import ObjectCache
def main():
    rows=[]
    with tempfile.TemporaryDirectory(prefix="ick-cache-contract-") as tmp:
        d=Path(tmp);cache=ObjectCache(d/"cache",limit=2)
        src=d/"main.c";header=d/"value.h";other=d/"lib.c";obj=d/"lib.o";exe=d/"exe"
        src.write_text('#include "value.h"\nextern int extra(void);\nint main(void){return VALUE+extra();}\n')
        header.write_text("#define VALUE 3\n")
        def lib(v):
            other.write_text(f"int extra(void){{return {v};}}\n");cache.call(["-c",str(other),"-o",str(obj)],d)
        def check(name,hit,value,level="-Og"):
            actual,_=cache.build(d,src,d,obj,exe,level=level)
            assert actual==hit,(name,actual)
            assert subprocess.run([str(exe)]).returncode==value,name
            rows.append(dict(case=name,hit=hit,exit=value))
        lib(4);check("cold",False,7);check("warm",True,7)
        lib(5);check("fresh-link",True,8)
        header.write_text("#define VALUE 7\n");check("header-change",False,12);check("header-warm",True,12)
        check("flags-change",False,12,"-O1")
        # Oldest entry evicted when a third one is inserted.
        header.write_text("#define VALUE 3\n");check("eviction",False,8)
        path,_=next(reversed(cache.entries.values()));path.write_bytes(b"corrupt")
        check("corrupt-object",False,8);check("repaired-object",True,8)
        src.write_text('#error intentional failure\n')
        for _ in range(2):
            try:cache.build(d,src,d,obj,exe)
            except subprocess.CalledProcessError:assert not exe.exists()
            else:raise AssertionError("accepted invalid input")
        rows.append(dict(case="failed-preprocess",rejected=True))
        src.write_text("int main(void){return 1/0;}\n")
        for _ in range(2):
            hit,diag=cache.build(d,src,d,obj,exe)
            assert not hit and b"warning:" in diag
        rows.append(dict(case="warning-not-reused",rejected=True))
    print(json.dumps(rows,indent=2))
if __name__=="__main__":main()
