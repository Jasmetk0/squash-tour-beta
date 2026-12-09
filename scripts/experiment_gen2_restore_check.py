"""EXPERIMENT — DO NOT MERGE. Import a production Run up to the revision before a production Restore,
perform the same Restore in L2 and compare the original content_hash."""
import json
import os
import sqlite3
import sys
import tempfile

from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
from beta_engine.experiment_gen2.runtime_l4 import runtime_class

Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4
src = sys.argv[1]
conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
rows = conn.execute("SELECT revision_id, sequence, kind, content_hash, change_summary_json FROM branch_saved_revisions "
                    "WHERE run_id='run' AND branch_id='branch' ORDER BY sequence").fetchall()
ok = True
for rid, seq, kind, chash, summary in rows:
    if kind != "branch_restore":
        continue
    s = json.loads(summary)
    target = s.get("target_saved_revision_id")
    path = tempfile.mktemp(suffix=".l2", dir=os.path.dirname(os.path.abspath(sys.argv[2])))
    store = L2Store(path, create=True)
    import_run_l2(src, store, max_sequence=seq - 1)
    rt = Runtime.open(store, "run", "branch", semantic=False)
    rt.restore(target, rid, previous_viewer_branch_id=s.get("previous_viewer_branch_id"),
               restored_viewer_branch_id=s.get("restored_viewer_branch_id"), semantic=False)
    got = rt.compat_content_hash()
    print(json.dumps({"restore_seq": seq, "target": target, "equal": got == chash, "l2": got, "production": chash}))
    ok &= got == chash
    rt.close(); store.close(); os.remove(path)
sys.exit(0 if ok else 1)
