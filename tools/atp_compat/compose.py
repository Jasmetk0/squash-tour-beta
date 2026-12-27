# Disposable probe adapted from ed17376a606b23eba6aef13fe405d1e94dd1309a, .github/workflows/atp-phase4-focused.yml.
from pathlib import Path
import subprocess
checks=Path(".checks")
def entries(root):
    return {f.relative_to(root) for f in (root/"src").rglob("*") if f.is_file()}
base=checks/"base"
paths=entries(base)
assert len(paths)>100
for name,expected in {"base":"c0adda32e6f395b9d2a374657316fba438ca16db","rng":"640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0","port":"9eafc4db30057f0984fad44b055e84eb2251a76f"}.items():
    assert subprocess.check_output(["git","-C",str(checks/name),"rev-parse","HEAD"],text=True).strip()==expected
def combine(*paths):
    import re
    p=subprocess.run(["diff3","-m",*paths],capture_output=True)
    if p.returncode:
        print(paths[0],p.stderr[:400])
        for conflict in re.findall(r'<<<<<<<.*?>>>>>>>[^\n]*',p.stdout.decode(),re.S)[:4]:
            print(conflict[:1100])
    p.check_returncode()
    return p.stdout
for name,count in [("rng",51),("port",33)]:
    other=checks/name
    assert paths.issubset(entries(other))
    changed=0
    for target in sorted(entries(other)):
        candidate=(other/target).read_bytes()
        original=(base/target).read_bytes() if target in paths else None
        if original==candidate:
            continue
        changed+=1
        data=target.read_bytes() if target.is_file() else None
        if data not in (original,candidate):
            assert original is not None and data is not None
            incoming=other/target
            if name=="port" and target.name=="native_creation.py":
                anchor=b"def _check_entry_result_format("
                start=candidate.index(b"def _check_root_origin(")
                end=candidate.index(b"def validate_origin(",start)
                before=candidate.index(anchor)
                assert before<start<end
                moved=candidate[:before]+candidate[start:end]+candidate[before:start]+candidate[end:]
                assert sorted(candidate.splitlines())==sorted(moved.splitlines())
                incoming=checks/"port_ordered.py"
                incoming.write_bytes(moved)
                print("Temporary ordering of both validation helpers")
            candidate=combine(target,base/target,incoming)
            if name=="port" and target.name=="native_creation.py":
                for helper in (b"_check_root_origin(",b"_check_rng_history("):
                    assert candidate.count(b"def "+helper)==1 and candidate.count(helper)==2
            print("Non-overlapping edits",name,target)
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_bytes(candidate)
    print("Applied backend paths",name,changed)
    assert changed==count
for t in (checks/"port"/"tests").rglob("*.py"):
    target=t.relative_to(checks/"port")
    assert not target.exists()
    target.write_bytes(t.read_bytes())
