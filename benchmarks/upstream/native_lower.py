"""Research lowering for exact generated templates, not a general compiler."""
import hashlib
import re
from ick_source import source

SYSLIB_SHA = "f538fb6d91706e7a5b87fb1e296c9c7b5eb94c9e5bd2b390d27b708c4aff9469"
CASES = ("arithmetic", "control", "scalar-stash", "stash", "direct-increment")

def boundary_source():
    pairs = [(0,0),(0,1),(1,0),(1,65535),(65535,1),(65535,65535),
             (32768,32768),(32767,1),(42,13),(13,42),(43690,21845)]
    lines, expected = [], []
    for a,b in pairs:
        for label in (1009,1010):
            lines += [f"DO .1 <- #{a}", f"DO .2 <- #{b}", "DO .3 <- #123",
                      "DO .4 <- #77", "DO .5 <- #55", "DO .6 <- #66",
                      "DO STASH .1 + .2 + .3 + .4 + .5 + .6",
                      f"DO ({label}) NEXT", "DO READ OUT .1 + .2 + .3 + .4 + .5 + .6",
                      "DO RETRIEVE .1 + .2 + .3 + .4 + .5 + .6",
                      "DO READ OUT .1 + .2 + .3 + .4 + .5 + .6"]
            result = (a+b if label==1009 else a-b)&65535
            flag = (1+(a+b>65535)) if label==1009 else 77
            expected += [a,b,result,flag,55,66,a,b,123,77,55,66]
    lines += ["DO GIVE UP"]
    return ("\n".join(s.replace("DO ","PLEASE DO ",1) if i%4==0 else s
                      for i,s in enumerate(lines))+"\n",
            "".join(f"{v}\n" for v in expected).encode())
