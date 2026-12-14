"""Create a disposable test tree. No ref is updated."""
from pathlib import Path
import subprocess

root = Path("trees")
base,guard,slot,mixed = (root/name for name in ("source","guard","candidate","mixed"))
for directory,pin in ((base,"60c378bf209b559c3809a7a6c0225aba5ee52089"),(guard,"241f8bda435fbcc14e6ca7b215f2c65bbe35abdb"),(slot,"da8e9fc46f86ef4dda902adf30bc416d9361572e"),(mixed,"a566d2bd472266ab6a00e9e6d1486a64a8e1f320")):
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=directory).strip()==pin
    print("PIN",directory,pin)
runtime="src/beta_engine/experiment_gen2/runtime_l5.py"
for filename in ("tests/api/test_gen2_internal.py","src/beta_engine/experiment_gen2/slot_encoding.py",runtime):
    dest = mixed/filename
    original = base/filename
    for incoming in (slot/filename,guard/filename):
        if original.read_bytes()==incoming.read_bytes():
            continue
        result=subprocess.run(["git","merge-file","-p",dest,original,incoming],capture_output=True)
        if result.returncode==0:
            print("CLEAN",incoming)
            dest.write_bytes(result.stdout)
            continue
        assert incoming==guard/runtime and result.returncode==1
        print("OVERLAP",incoming)
        # Only permit the known guard deletion adjacent to the explicit Finals hook.
        start="    def execute(self, request_json, *, journal=True):\n"
        end="    def _preview_slot("
        old=original.read_text().split(start)[1].split(end)[0]
        theirs=dest.read_text().split(start)[1].split(end)[0]
        assert theirs.endswith(old) and "with _STEP_LOCK, confirming(self):" in theirs
        assert theirs.count(old)==1 and dest.read_text().count(old)==1
        updated=incoming.read_text().split(start)[1].split(end)[0]
        assert incoming.read_text()==original.read_text().replace(old,updated)
        dest.write_text(dest.read_text().replace(old,updated))
    subprocess.run(["git","add","--",filename],cwd=mixed,check=True)
subprocess.run(["git","diff","--cached","--check"],cwd=mixed,check=True)
print("TREE",subprocess.check_output(["git","write-tree"],cwd=mixed,text=True).strip())
