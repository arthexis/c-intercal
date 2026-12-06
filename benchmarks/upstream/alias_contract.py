"""Differential tests of actual SLAT bindings with and without -N."""
import argparse,json,os
from pathlib import Path
import tempfile
from compiler_contract import compile_run,polite

def fixtures():
    # Every eligible program contains a syslib call; the final GIVE UP
    # and closed control-flow constraints are retained.
    def prog(lines): return polite(lines+["DO GIVE UP"])
    common=["DO .1 <- #7","DO .2 <- #8","DO (1009) NEXT","DO READ OUT .3"]
    yield "rebind-stash",prog([
        "DO .11 <- #10","DO .12 <- #20","DO .13 <- #30",
        "DO .14 <- .13/.11","DO STASH .13","DO .14 <- .13/.12",
        "DO .13 <- #21","DO READ OUT .11 + .12 + .13",
        "DO RETRIEVE .13","DO .13 <- #11","DO READ OUT .11 + .12 + .13",
        *common]),True,b"10\n21\n21\n11\n21\n11\n15\n"
    yield "chain-rebind",prog([
        "DO .11 <- #10","DO .12 <- #20","DO .13 <- #30",
        "DO .14 <- .13/.11","DO .14 <- .15/.13","DO .15 <- #12",
        "DO READ OUT .11 + .15","DO .14 <- .13/.12",
        "DO .15 <- #22","DO READ OUT .11 + .12 + .15",*common
        ]),True,b"12\n12\n12\n22\n22\n15\n"
    yield "syslib-guard",prog([
        "DO .11 <- #7","DO STASH .1","DO .14 <- .1/.11",
        "DO .2 <- #8","DO (1009) NEXT","DO READ OUT .3 + .11",
        "DO RETRIEVE .1",*common]),True,b"15\n7\n15\n"
    yield "self-cycle",prog([
        "DO .11 <- #7","DO .14 <- .11/.11","DO .11 <- #9",
        "DO READ OUT .11",*common]),True,b"9\n15\n"
    yield "ignore",prog([
        "DO .11 <- #10","DO .14 <- .13/.11","DO IGNORE .11",
        "DO .13 <- #20","DO READ OUT .11 + .13",
        "DO REMEMBER .11","DO .13 <- #21","DO READ OUT .11 + .13",
        *common]),False,b"10\n10\n21\n21\n15\n"
    yield "reverse-expression",prog([
        "DO .11 <- #10","DO .12 <- #3","DO .14 <- .13/'.11~.12'",
        "DO READ OUT .13","DO .13 <- #5","DO READ OUT .11 + .12 + .13",
        *common]),False,b"2\n5\n65535\n5\n15\n"
    yield "plain-transfers",prog([
        "DO .11 <- #65535","DO .14 <- .13/.11",
        "DO .15 <- .11","DO :11 <- .15","DO .16 <- #0",
        "DO READ OUT .13 + .15 + :11 + .16",*common
        ]),True,b"65535\n65535\n65535\n0\n15\n"
    yield "bound-guard-rebind",prog([
        "DO .11 <- #7","DO .12 <- #9","DO STASH .1",
        "DO .14 <- .1/.11","DO .2 <- #8","DO (1009) NEXT",
        "DO .14 <- .1/.12","DO .2 <- #8","DO (1009) NEXT",
        "DO READ OUT .3 + .11 + .12","DO RETRIEVE .1",*common
        ]),True,b"17\n7\n1\n15\n" # syslib mutates the aliased target; pristine -Of verified
    yield "wide-alias",prog([
        "DO :11 <- #0$#7","DO :12 <- #0$#3",
        "DO :14 <- :12/:11","DO :12 <- #0$#9",
        "DO READ OUT :11 + :12",*common]),True,b"65\n65\n15\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('ick','include','lib','syslib','output'): p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--case',action='append')
    p.add_argument('--source',type=Path)
    a=p.parse_args(); rows=[]
    with tempfile.TemporaryDirectory(prefix='ick-alias-') as tmp:
        d=Path(tmp);base=['gcc','-O2','-I'+str(a.include.resolve()),'-L'+str(a.lib.resolve())]
        for name,t,eligible,expected in fixtures():
            if a.case and name not in a.case: continue
            args=(str(a.ick.resolve()),base,d,t)
            stock=compile_run(*args,['-b','-Of'],a.syslib.resolve())
            opt=compile_run(*args,['-b','-OfN'],a.syslib.resolve())
            if stock[0] or bool(opt[0])!=eligible or stock[1]!=opt[1] or (expected is not None and stock[1]!=(0,expected,[])):
                raise RuntimeError(f'{name}: stock={stock!r} native={opt!r} expected={expected!r}')
            row=dict(case=name,sites=opt[0],exit=opt[1][0],stdout=opt[1][1].decode(),diagnostics=[x.decode() for x in opt[1][2]])
            rows.append(row);print(row,flush=True)
        if a.source and (not a.case or 'backtracking' in a.case):
            t=(a.source/'pit/tests/permute.i').read_text()
            # Introduce a harmless actual binding before the upstream
            # choicepoint and exercise its getter on all restored paths.
            t=t.replace("MAYBE DON'T GIVE UP","DO .14 <- .13/.1\n\tMAYBE DON'T GIVE UP",1)
            t=t.replace("DO READ OUT .1","DO READ OUT .13")
            args=(str(a.ick.resolve()),base,d,t)
            stock=compile_run(*args,['-b','-m'],a.syslib.resolve(),'-lickmt')
            opt=compile_run(*args,['-b','-m','-N'],a.syslib.resolve(),'-lickmt')
            if stock[0] or opt[0] or stock[1]!=opt[1] or stock[1][0] or len(stock[1][1].splitlines())!=5040:
                raise RuntimeError("alias backtracking mismatch")
            rows.append(dict(case="backtracking",sites=0,lines=5040))
            print(rows[-1],flush=True)
    a.output.write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
