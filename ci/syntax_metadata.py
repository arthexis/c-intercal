"""Native metadata contract: numeric parsed labels, no generated files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

tree = Path(sys.argv[1]).resolve()
env = dict(os.environ, ICKCSKELDIR=str(tree), ICKINCLUDEDIR=str(tree),
           ICKLIBDIR=str(tree), ICKSYSDIR=str(tree/"pit/lib"),
           CC="/bin/false")
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/"program.i"
    def metadata(source):
        path.write_text(source)
        result = subprocess.run([str(tree/"ick"), "--syntax-metadata", path.name],
            cwd=tmp, env=env, capture_output=True, timeout=15, check=True)
        assert sorted(p.name for p in Path(tmp).iterdir()) == ["program.i"]
        obj = json.loads(result.stdout)
        assert obj["version"] == 1
        for key in ("definitions","next","other_targets","onespots","twospots"):
            assert obj[key] == sorted(set(obj[key])), obj
        return obj
    base = "DO .1 <- #4800\nPLEASE DO GIVE UP\nDO GIVE UP\nDO GIVE UP\n"
    assert metadata(base)["next"] == []
    obj = metadata("DO .1 <- #42\nPLEASE DO (4 8 0 0)\nNEXT\nDO READ OUT .8 + .9 + .10\nDO GIVE UP\n")
    assert obj["next"] == [4800] and obj["definitions"] == []
    assert obj["onespots"] == [1,8,9,10]
    obj = metadata("DO .1 <- #1\nPLEASE DO (4800) NEXT\nDO READ OUT .1\nDO GIVE UP\n(4800) PLEASE DO .1 <- #42\nDO RESUME #1\n")
    assert obj["next"] == obj["definitions"] == [4800]
    obj = metadata("DO .1 <- #2\nPLEASE DO .2 <- #3\nDO (1000) NEXT\nDO READ OUT .3\nDO GIVE UP\n")
    assert 1000 in obj["next"] and 1000 in obj["definitions"]
    obj = metadata(base+"DO NOTE (4800) */\n")
    assert not obj["next"]
    obj = metadata("DO .1 <- #42\nPLEASE ABSTAIN FROM (4800)\nDO GIVE UP\nDO GIVE UP\n")
    assert obj["other_targets"] == [4800]
    path.write_text("(4800) DO .1 <- #1\n(4800) PLEASE DO GIVE UP\nDO GIVE UP\nDO GIVE UP\n")
    bad = subprocess.run([str(tree/"ick"), "--syntax-metadata", path.name],
                         cwd=tmp, env=env, capture_output=True, timeout=15)
    assert bad.returncode != 0 and not bad.stdout, bad
    print("native syntax metadata contract passed")

subprocess.run([sys.executable, Path(__file__).resolve().parents[1] /
                "benchmarks/upstream/scalar_contract.py", tree], check=True)
subprocess.run([sys.executable, Path(__file__).resolve().parents[1] /
                "benchmarks/upstream/scalar_wasm_contract.py", tree], check=True)
