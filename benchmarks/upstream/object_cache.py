"""Bounded research cache: exact preprocessed C -> object, within one process.

No persistent or cross-user trust, no compiler integration. Fixed GCC
invocation and environment, private temporary directory, fresh preprocessing
and linking on every request. Never normalize source or cache failures.
"""
import hashlib,os,shutil,subprocess
from collections import OrderedDict
from pathlib import Path

def digest(data):return hashlib.sha256(data).hexdigest()
class ObjectCache:
    def __init__(self,root,limit=16):
        self.root=Path(root).resolve();self.root.mkdir(mode=0o700)
        self.gcc=str(Path(shutil.which("gcc")).resolve())
        self.env={"PATH":"/usr/bin:/bin","LC_ALL":"C","TZ":"UTC"}
        self.limit=limit;self.entries=OrderedDict()
        # Process-local cache only, immutable toolchain assumed during a run.
        self.identity=digest(Path(self.gcc).read_bytes()+subprocess.check_output([self.gcc,"-v"],stderr=subprocess.STDOUT,env=self.env))
    def call(self,args,cwd):
        return subprocess.run([self.gcc,*args],cwd=cwd,env=self.env,capture_output=True,check=True,timeout=60)
    def build(self,cwd,source,include,library,exe,level="-Og",reuse=True):
        cwd=Path(cwd);pp=cwd/"cache-input.i";obj=cwd/"cache-output.o"
        obj.unlink(missing_ok=True);Path(exe).unlink(missing_ok=True)
        pre=self.call([level,"-E","-I"+str(include),str(source),"-o",str(pp)],cwd)
        data=pp.read_bytes()
        key=digest(repr((self.identity,str(cwd.resolve()),level,str(pp),str(obj))).encode()+b"\0"+data)
        item=self.entries.get(key) if reuse else None
        hit=False
        if item:
            path,want=item
            if path.is_file() and digest(path.read_bytes())==want:
                shutil.copyfile(path,obj);self.entries.move_to_end(key);hit=True
            else:
                self.entries.pop(key);path.unlink(missing_ok=True)
        if not hit:
            result=self.call([level,"-x","cpp-output","-c",str(pp),"-o",str(obj)],cwd)
            # A warning-producing object must be compiled again next time.
            if reuse and not result.stdout and not result.stderr and obj.stat().st_size<=8*1024*1024:
                dest=self.root/key;temp=self.root/(key+".tmp")
                shutil.copyfile(obj,temp);os.replace(temp,dest)
                self.entries[key]=(dest,digest(dest.read_bytes()))
                while len(self.entries)>self.limit:
                    _,(old,_)=self.entries.popitem(last=False);old.unlink()
        else:result=None
        link=self.call([str(obj),str(library),"-o",str(exe)],cwd)
        return hit,pre.stderr+(result.stderr if result else b"")+link.stderr
