"""Build all linked compiler and runtime translation units with ASan/UBSan."""
import argparse,concurrent.futures,json,subprocess
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run import compile_command
SAN=["-O1","-g","-fcommon","-fsanitize=address,undefined","-fno-sanitize-recover=all","-fno-omit-frame-pointer"]
COMPILER="feh2 dekludge ick_lose fiddle perpet uncommon parser lexer".split()
RUNTIME="cesspool numerals ick_lose fiddle arrgghh clc-cset uncommon atari baudot ebcdic latin1".split()
def build(tree,d,resume=False):
    d.mkdir(parents=True,exist_ok=True)
    oil=sorted(p.stem for p in tree.glob("oilout*.c"));assert oil
    names=sorted(set(COMPILER+RUNTIME+oil+["unravel","ick_ec","yuk"]))
    def one(name):
        src=tree/(name+".c")
        if not src.exists():src=tree/"src"/(name+".c")
        obj=d/(name+".o")
        if resume and obj.exists() and subprocess.run(["readelf","-h",str(obj)],capture_output=True).returncode==0:return
        compile_command(["gcc",*SAN,"-DHAVE_CONFIG_H","-DYYDEBUG","-DICK_HAVE_STDINT_H=1",'-DICKINCLUDEDIR="/usr/local/include/ick-0.29"','-DICKDATADIR="/usr/local/share/ick-0.29"','-DICKBINDIR="/usr/local/bin"','-DICKLIBDIR="/usr/local/lib"',"-I"+str(tree),"-I"+str(tree/"src"),"-c",str(src),"-o",str(obj)],d)
        print(name,flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(one,names))
    def objects(names):return [str(d/(n+".o")) for n in names]
    compile_command(["gcc",*SAN,"-no-pie",*objects(COMPILER+oil),"-o",str(d/"ick")],d)
    for lib,extra in (("libick.a",[]),("libickmt.a",["unravel"]),("libickec.a",["ick_ec"]),("libyuk.a",["yuk"])):
        (d/lib).unlink(missing_ok=True)
        subprocess.run(["ar","rcs",str(d/lib),*objects((RUNTIME+extra) if lib!="libyuk.a" else extra)],check=True)
    (d/"coverage.json").write_text(json.dumps(dict(compiler=COMPILER+oil,runtime=RUNTIME+["unravel","ick_ec","yuk"],sanitizers=SAN),indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--tree",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--resume",action="store_true");a=p.parse_args();build(a.tree.resolve(),a.output.resolve(),a.resume)
