"""Research-only Linux/GCC object cache, trusted local toolchain/workspace."""
import hashlib,os,platform,re,shutil,sqlite3,stat,subprocess,tempfile,time,threading
from pathlib import Path
from object_cache import digest
class ToolchainChanged(RuntimeError):pass
def stamp(path):
    try:
        # lstat records the link itself; stat records the final target.
        # Resolution was already recorded at fingerprint time. Avoid
        # walking every path component during each hot-path check.
        a=os.lstat(path);b=os.stat(path)
        return tuple((v.st_dev,v.st_ino,v.st_mode,v.st_size,v.st_mtime_ns,v.st_ctime_ns) for v in (a,b))
    except FileNotFoundError:return None
class PersistentCache:
    def __init__(self,root,limit=16,max_bytes=64*1024*1024,extra_tools=(),extra_files=()):
        self.root=Path(root).absolute()
        self.root.mkdir(mode=0o700,exist_ok=True)
        st=self.root.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
            raise ValueError("cache directory must be private and owned")
        if limit<1 or max_bytes<1:raise ValueError("invalid capacity")
        self.gcc=str(Path(shutil.which("gcc",path="/usr/bin:/bin")).resolve())
        self.env={"PATH":"/usr/bin:/bin","LC_ALL":"C","TZ":"UTC"}
        self.limit=limit;self.max_bytes=max_bytes
        self.extra_tools=tuple(extra_tools);self.extra_files=tuple(extra_files)
        self.watched={};self.lock=threading.RLock()
        self.identity,self.manifest=self.fingerprint()
        self.check_current()
        self.db=sqlite3.connect(self.root/"objects.sqlite",timeout=10,isolation_level=None,check_same_thread=False)
        self.db.execute("PRAGMA busy_timeout=10000")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA auto_vacuum=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS objects (key TEXT PRIMARY KEY, sha TEXT, data BLOB, touched INTEGER)")
        self.db.execute("CREATE TABLE IF NOT EXISTS clock (id INTEGER PRIMARY KEY CHECK(id=1), tick INTEGER)")
        self.db.execute("INSERT OR IGNORE INTO clock VALUES(1,0)")
        self.db.execute("CREATE TABLE IF NOT EXISTS policy (id INTEGER PRIMARY KEY CHECK(id=1), entries INTEGER, bytes INTEGER)")
        self.db.execute("INSERT OR IGNORE INTO policy VALUES(1,?,?)",(limit,max_bytes))
        if self.db.execute("SELECT entries,bytes FROM policy WHERE id=1").fetchone()!=(limit,max_bytes):
            self.db.close();raise ValueError("cache capacity policy mismatch")
    def call(self,args,cwd=None,data=None):
        return subprocess.run([self.gcc,*args],cwd=cwd,input=data,env=self.env,capture_output=True,check=True,timeout=60)
    def fingerprint(self):
        # Fixed flags, no plugins/LTO/custom specs; immutable during session.
        manifest={}
        def watch(p):
            p=Path(p).absolute()
            self.watched.setdefault(str(p),stamp(p))
            self.watched.setdefault(str(p.parent),stamp(p.parent))
        def add(p):
            watch(p)
            p=Path(p).resolve(strict=True)
            watch(p)
            if str(p) not in manifest:
                with p.open("rb") as f:
                    h=hashlib.sha256()
                    for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
                manifest[str(p)]=h.hexdigest()
            return p
        for p in ("/usr/bin/gcc","/bin/gcc","/usr/bin/as","/usr/bin/ld",
                  "/etc/ld.so.cache","/etc/ld.so.preload","/etc/ld.so.conf"):
            watch(p)
        tools=[self.gcc,*self.extra_tools]
        for name in ("cc1","as","collect2","ld"):
            v=self.call(["-print-prog-name="+name]).stdout.decode().strip()
            tools.append(v if "/" in v else shutil.which(v,path=self.env["PATH"]))
        for tool in tools:
            p=add(tool)
            q=subprocess.run(["/usr/bin/ldd",str(p)],env=self.env,capture_output=True,text=True,timeout=20)
            if q.returncode and "not a dynamic executable" not in q.stderr+q.stdout:
                raise ValueError("unresolved tool dependencies")
            if "not found" in q.stdout:raise ValueError("missing shared dependency")
            for lib in re.findall(r"(?:=>\s+|^\s*)(/[^\s]+)",q.stdout,re.M):add(lib)
        for name in ("specs","libgcc.a"):
            v=self.call(["-print-file-name="+name]).stdout.decode().strip()
            if v!=name:add(v)
        for p in (*self.extra_files,Path(__file__),"/etc/ld.so.cache","/etc/ld.so.preload","/etc/ld.so.conf"):
            watch(p)
            if Path(p).is_file():add(p)
        metadata=[platform.machine(),platform.system(),self.env,digest(Path(__file__).read_bytes())]
        for opt in ("-v","-dumpspecs","-dumpmachine","-dumpfullversion","-print-search-dirs"):
            q=self.call([opt]);metadata.append((opt,q.stdout.hex(),q.stderr.hex()))
        return digest(repr((sorted(manifest.items()),metadata)).encode()),manifest
    def check_current(self):
        if any(stamp(p)!=v for p,v in self.watched.items()):
            raise ToolchainChanged("toolchain or dependency changed; reopen cache session")
    def close(self):self.db.close()
    def lookup(self,key):
        with self.lock:return self._lookup(key)
    def _lookup(self,key):
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row=self.db.execute("SELECT sha,data FROM objects WHERE key=?",(key,)).fetchone()
            if row and isinstance(row[1],bytes) and digest(row[1])==row[0]:
                self.db.execute("UPDATE clock SET tick=tick+1 WHERE id=1")
                self.db.execute("UPDATE objects SET touched=(SELECT tick FROM clock) WHERE key=?",(key,))
                data=row[1]
            else:
                self.db.execute("DELETE FROM objects WHERE key=?",(key,));data=None
            self.db.execute("COMMIT");return data
        except sqlite3.Error:
            return None
        finally:
            if self.db.in_transaction:self.db.rollback()
    def publish(self,key,data):
        self.publish_batch([(key,data)])
    def publish_batch(self,entries,validate=None):
        if not entries or any(len(data)>min(self.max_bytes,8*1024*1024)
                              for _,data in entries):return
        with self.lock:self._publish(entries,validate)
    def _publish(self,entries,validate):
        try:
            self.db.execute("BEGIN IMMEDIATE")
            for key,data in entries:
                self.db.execute("UPDATE clock SET tick=tick+1 WHERE id=1")
                self.db.execute("INSERT OR REPLACE INTO objects VALUES(?,?,?,(SELECT tick FROM clock))",(key,digest(data),data))
            while True:
                n,size=self.db.execute("SELECT count(*),coalesce(sum(length(data)),0) FROM objects").fetchone()
                if n<=self.limit and size<=self.max_bytes:break
                self.db.execute("DELETE FROM objects WHERE key=(SELECT key FROM objects ORDER BY touched,key LIMIT 1)")
            if validate is not None:validate()
            self.db.execute("COMMIT")
        except sqlite3.Error:
            return
        finally:
            if self.db.in_transaction:self.db.rollback()
    def build(self,cwd,source,include,library,exe,level="-Og",reuse=True,stages=None,validate=None,pending=None):
        if level not in ("-Og","-O0","-O1","-O2"):raise ValueError("unsupported flags")
        cwd=Path(cwd).resolve();exe=Path(exe).absolute()
        exe.unlink(missing_ok=True)
        stages=stages if stages is not None else {}
        validate=validate or (lambda:None)
        start=time.perf_counter_ns()
        pre=self.call([level,"-E","-I"+str(include),str(source)],cwd)
        stages["preprocess_ms"]=(time.perf_counter_ns()-start)/1e6
        start=time.perf_counter_ns()
        data=pre.stdout
        key=digest(repr(("ick-object-v1",self.identity,str(cwd),level)).encode()+b"\0"+data)
        objdata=self.lookup(key) if reuse else None
        hit=objdata is not None
        stages["object_lookup_ms"]=(time.perf_counter_ns()-start)/1e6
        # Fixed stdin name, deterministic seed, per-invocation object and link
        # paths. No generated-C identifier rewriting or shared scratch files.
        with tempfile.TemporaryDirectory(prefix=".ick-object-",dir=exe.parent) as tmp:
            obj=Path(tmp)/"object.o";out=Path(tmp)/"program"
            diag=pre.stderr
            start=time.perf_counter_ns()
            if hit:obj.write_bytes(objdata)
            else:
                q=self.call([level,"-frandom-seed="+key,"-x","cpp-output","-c","-","-o",str(obj)],cwd,data)
                diag+=q.stderr
                stages["object_compile_ms"]=(time.perf_counter_ns()-start)/1e6
                clean_object=not q.stderr and not q.stdout
                validate()
            if hit:stages["object_restore_ms"]=(time.perf_counter_ns()-start)/1e6
            start=time.perf_counter_ns()
            q=self.call([str(obj),str(library),"-o",str(out)],cwd)
            stages["link_ms"]=(time.perf_counter_ns()-start)/1e6
            validate()
            os.replace(out,exe)
            if reuse and not hit and clean_object and not diag and not q.stderr and not q.stdout:
                entry=(key,obj.read_bytes())
                if pending is None:
                    start=time.perf_counter_ns()
                    self.publish(*entry)
                    stages["object_publish_ms"]=(time.perf_counter_ns()-start)/1e6
                else:
                    pending.append(entry)
            return hit,diag+q.stderr
