"""Optional in-process compiler session; no services or default integration."""
import fcntl,os,queue,stat,subprocess,threading,time
from pathlib import Path
from persistent_cache import PersistentCache,ToolchainChanged
from object_cache import digest
RECEIPT=b"ICK_FRONTEND_CACHE_V1\n"
class SessionBusy(RuntimeError):pass
class FrontendFailure(RuntimeError):
    def __init__(self,q):
        self.stdout=q.stdout;self.stderr=q.stderr;self.returncode=q.returncode
        super().__init__(q.stderr.decode(errors="replace"))
def ms(start):return (time.perf_counter_ns()-start)/1e6
class CompilerSession:
    """Fixed binary INTERCAL recipe, trusted local toolchain and private root.

    Up to four active requests. Slot paths remain stable across reopen.
    Callers receive immutable executable bytes, not shared output paths.
    Close only after all caller threads have joined.
    """
    def __init__(self,tree,root,workers=2):
        if not 1<=workers<=4:raise ValueError("workers must be 1..4")
        self.tree=Path(tree).resolve();self.root=Path(root).absolute()
        self.root.mkdir(mode=0o700,exist_ok=True)
        st=self.root.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
            raise ValueError("private session directory required")
        self.guard=open(self.root/"session.lock","a+b")
        self.closed=False;self.state=threading.Lock();self.active=0;self.max_requests=2*workers
        try:
            fcntl.flock(self.guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            self.guard.close();raise SessionBusy("another session owns this root")
        try:
            self.slots=queue.Queue(workers)
            for i in range(workers):
                slot=self.root/f"slot-{i}";slot.mkdir(mode=0o700,exist_ok=True)
                self.slots.put(slot)
            self.env={"PATH":"/usr/bin:/bin","LC_ALL":"C","TZ":"UTC","CC":"gcc",
                **{k:str(self.tree) for k in ("ICKINCLUDEDIR","ICKLIBDIR","ICKCSKELDIR")},
                "ICKSYSDIR":str(self.tree/"pit/lib"),
                **{k:"1" for k in ("ICK_EXPERIMENTAL_COMPACT_SYSLIB",
                   "ICK_EXPERIMENTAL_COMPACT_ALIASES","ICK_EXPERIMENTAL_SHARED_GUARDS",
                   "ICK_EXPERIMENTAL_STABLE_CALLBACKS","ICK_EXPERIMENTAL_FRONTEND_RECEIPT")}}
            files=[self.tree/p for p in ("ick-wrap.c","pit/lib/syslib.i","pit/lib/floatlib.i",
                    "coopt.sh","pit/lib/coopt.sh","libick.a")]
            for p in ("ick","ick-wrap.c","pit/lib/syslib.i","pit/lib/floatlib.i","libick.a"):
                if not (self.tree/p).is_file():raise ValueError("incomplete fixed compiler tree: "+p)
            files.append(Path(__file__))
            self.cache=PersistentCache(self.root/"cache",limit=64,
                extra_tools=(self.tree/"ick",),extra_files=files)
        except BaseException:
            self.guard.close();raise
    def close(self):
        with self.state:
            if self.active:raise SessionBusy("active requests")
            if not self.closed:
                self.closed=True;self.cache.close();self.guard.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def compile(self,source,level="-Og",reuse=True,wait=5):
        if not isinstance(source,bytes) or len(source)>1024*1024:
            raise ValueError("source must be bytes, at most 1 MiB")
        if not 0<=wait<=60:raise ValueError("invalid admission timeout")
        start=time.perf_counter_ns()
        with self.state:
            if self.closed:raise RuntimeError("session closed")
            if self.active>=self.max_requests:raise SessionBusy("request capacity reached")
            self.active+=1
        slot=None
        try:
            try:slot=self.slots.get(timeout=wait)
            except queue.Empty:raise SessionBusy("compiler slots occupied")
            stages={"queue_ms":ms(start)}
            return self._build(slot,source,level,reuse,stages,start)
        finally:
            if slot is not None:self.slots.put(slot)
            with self.state:self.active-=1
    def _build(self,slot,source,level,reuse,stages,start):
        if level not in ("-Og","-O0","-O1","-O2"):raise ValueError("unsupported flags")
        def validate():
            t=time.perf_counter_ns();self.cache.check_current()
            stages["validate_ms"]=stages.get("validate_ms",0)+ms(t)
        validate()
        f=slot/"program.i";c=slot/"program.c";exe=slot/"program"
        for p in (c,exe):p.unlink(missing_ok=True)
        pending=[]
        key=digest(repr(("ick-frontend-v1",self.cache.identity,str(slot),
                 sorted(self.env.items()),"-b -OfN -c")).encode()+b"\0"+source)
        try:
            f.write_bytes(source)
            t=time.perf_counter_ns()
            data=self.cache.lookup(key) if reuse else None
            stages["frontend_lookup_ms"]=ms(t)
            front_hit=data is not None;admitted=front_hit;diagnostics=b"";out=b""
            t=time.perf_counter_ns()
            if front_hit:c.write_bytes(data)
            else:
                q=subprocess.run([str(self.tree/"ick"),"-b","-OfN","-c",f.name],
                     cwd=slot,env=self.env,capture_output=True,timeout=30)
                if q.returncode or not c.is_file() or not c.stat().st_size:
                    raise FrontendFailure(q)
                admitted=q.stdout==RECEIPT and not q.stderr
                out=b"" if q.stdout==RECEIPT else q.stdout
                diagnostics=q.stderr;data=c.read_bytes()
            stages["frontend_ms"]=ms(t)
            validate()
            hit,diag=self.cache.build(slot,c,self.tree,self.tree/"libick.a",exe,
                      level=level,reuse=reuse,stages=stages,validate=validate,pending=pending)
            diagnostics+=diag
            if reuse and admitted and not front_hit and not diagnostics:
                pending.append((key,data))
            result=dict(executable=exe.read_bytes(),frontend_hit=front_hit,object_hit=hit,
                        admitted=admitted,stdout=out,stderr=diagnostics,stages=stages)
            validate()
            if pending:
                t=time.perf_counter_ns()
                self.cache.publish_batch(pending,validate)
                stages["cache_publish_ms"]=ms(t)
                validate()
            stages["total_ms"]=ms(start)
            return result
        finally:
            for p in (f,c,exe):p.unlink(missing_ok=True)
