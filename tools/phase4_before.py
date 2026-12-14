"""On the private W5 file, invoke the pre-change server with the identical Saved pointer."""
from tools.gen2_fax_boundary import ROOT, SOURCE, REPORT, admin_check, source_identity
from tools.gen2_fax_regular import sha, STORE
import json
from pathlib import Path
import beta_engine.experiment_gen2.edition_inspection as original


assert Path(original.__file__).resolve().is_relative_to(Path("reference/src").resolve())
before = sha(STORE)
run, branch, _, _ = source_identity(SOURCE, "v5")
report = json.loads(REPORT.read_text())
final = report["weeks"][-1]["new_state"]
assert report["weeks"][-1]["week"] == 5
planned = [f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 8)]
timings = admin_check(run, branch, final, planned, 5)
assert sha(STORE) == before
assert timings["view"] == "6529a5c71ff09b2a8566337d34d7e8f54aaeb403a3306c29ef5c69531b7bdf38"
print("PHASE4_PAIRED_BEFORE", json.dumps(timings))
(ROOT / "paired-before.json").write_text(json.dumps(timings))
for kind in ("cold","warm"):
    (ROOT / f"admin-get-05-{kind}.json").rename(ROOT / f"before-05-{kind}.json")
