"""Differential scalar data-flow contracts, with an exact generated-C fallback."""
import argparse,json,os,tempfile
from pathlib import Path
from compiler_contract import compile_run,polite,deep_program
from alias_contract import fixtures as alias_fixtures
def fixtures(tree):
    def p(lines):return polite(lines+["DO GIVE UP"])
    yield "locals-join",p([
        "DO .11 <- #10","DO :11 <- #65535$#65535","DO (20001) NEXT",
        "DO .11 <- #99","(20001) DO FORGET #1","DO .12 <- .11",
        "DO .1 <- .12","DO .2 <- #1","DO (1009) NEXT",
        "DO READ OUT .11 + .12 + :11 + .3"]),b"10\n10\n4294967295\n11\n",["ick_local0_","ick_local1_"],["-b","-Of"],"-lick"
    yield "stash-local-exclusion",p([
        "DO .11 <- #7","DO .12 <- #9","DO STASH .11",
        "DO .11 <- #99","DO .12 <- #10","DO RETRIEVE .11",
        "DO .1 <- .11","DO .2 <- .12","DO (1009) NEXT",
        "DO READ OUT .11 + .12 + .3"]),b"7\n10\n17\n",["ick_local0_"],["-b","-Of"],"-lick"
    yield "checked-proofs",p([
        "DO .1 <- #65535","DO .2 <- #0","DO (1000) NEXT","DO READ OUT .3",
        "DO .1 <- #65535","DO .2 <- #1","DO (1030) NEXT","DO READ OUT .3",
        "DO .1 <- #100","DO .2 <- #200","DO (1000) NEXT","DO READ OUT .3"
        ]),b"65535\n65535\n300\n",["proved checked arithmetic range"],["-b","-Of"],"-lick"
    yield "overflow-join",p([
        "DO .1 <- #65535","DO (20001) NEXT","DO .1 <- #1",
        "(20001) DO FORGET #1","DO .2 <- #1","DO (1000) NEXT"
        ]),None,[],["-b","-Of"],"-lick"
    yield "overflow-multiply",p(["DO .1 <- #65535","DO .2 <- #2","DO (1030) NEXT"]),None,[],["-b","-Of"],"-lick"
    yield "depth80",deep_program(80),None,[],["-b","-Of"],"-lick"
    for name,t,eligible,oracle in alias_fixtures():
        yield "alias-"+name,t,oracle,[],["-b","-Of"],"-lick"
    yield "backtracking",(tree/"pit/tests/permute.i").read_text(),None,[],["-b","-m"],"-lickmt"
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tree",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--case",action="append")
    a=p.parse_args();tree=a.tree.resolve();rows=[]
    os.environ.update(ICKINCLUDEDIR=str(tree),ICKLIBDIR=str(tree),ICKCSKELDIR=str(tree))
    with tempfile.TemporaryDirectory(prefix="ick-dataflow-") as tmp:
        d=Path(tmp);base=["gcc","-O2","-I"+str(tree),"-L"+str(tree)]
        for name,t,oracle,markers,flags,lib in fixtures(tree):
            if a.case and name not in a.case:continue
            args=(str(tree/"ick"),base,d,t)
            syslib=tree/"pit/lib/syslib.i"
            stock=compile_run(*args,flags,syslib,lib)
            opt=compile_run(*args,[*flags,"-N"],syslib,lib)
            c=(d/"program.c").read_text()
            disabled=compile_run(args[0],[*base,"-DICK_DISABLE_SCALAR_DATAFLOW"],d,t,[*flags,"-N"],syslib,lib)
            assert stock[1]==opt[1]==disabled[1],(name,stock,opt,disabled)
            if oracle is not None:assert opt[1]==(0,oracle,[]),(name,opt)
            for marker in markers:assert marker in c,(name,marker)
            if name.startswith("overflow"):
                assert "proved checked arithmetic range" not in c and any(x.startswith(b"ICL000I") for x in opt[1][2])
            if name=="depth80":assert any(x.startswith(b"ICL123I") for x in opt[1][2])
            if name=="backtracking":assert len(opt[1][1].splitlines())==5040 and "ick_local0_" not in c
            if name in ("alias-ignore","alias-reverse-expression"):assert "guarded direct alias" not in c
            row=dict(case=name,exit=opt[1][0],lines=len(opt[1][1].splitlines()),locals=c.count("=0;\n#endif"),guards=c.count("ICK_DF_GUARD(!"),ranges=c.count("proved checked arithmetic range"),aliases=c.count("guarded direct alias"))
            rows.append(row);print(row,flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
