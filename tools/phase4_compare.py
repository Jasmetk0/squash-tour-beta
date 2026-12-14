"""Cross-check a reconstructed FAX v5 snapshot against authenticated run 49181250025."""
import json
import os
import sys
import zipfile
from pathlib import Path

from tools.gen2_fax_regular import ROOT, REPORT, observations, sha


def compare(week):
    with zipfile.ZipFile(Path(os.environ["RUNNER_TEMP"]) / "16713153341.zip") as archive:
        original = json.loads(archive.read(f"boundary-{week:02}.json"))
        prior = json.loads(archive.read("weeks.json"))
    snapshot = ROOT / f"boundary-{week:02}.db"
    now = json.loads(snapshot.with_suffix(".json").read_text())
    actual = json.loads(REPORT.read_text())
    assert now["database"] == sha(snapshot)
    for field in ("history", "confirmed", "completed", "open", "original", "ids"):
        assert original[field] == now[field], field
    for field in ("players", "view"):
        assert original["admin"][field] == now["admin"][field], field
    assert prior["replay"]["anchor"] == "not-used"
    assert prior["paired_through"] == 13
    assert len(actual["weeks"]) == week - 2
    for left, right in zip(prior["weeks"][:week - 2], actual["weeks"], strict=True):
        assert observations(left) == observations(right), (left["week"], right["week"])
    proof = dict(week=week, saved=len(now["history"]), confirmed=now["confirmed"],
                 original_bytes=original["bytes"], original_sha=original["database"],
                 same_sqlite=original["database"] == now["database"],
                 database=now["database"], size=now["bytes"], state=actual["weeks"][-1]["new_state"],
                 admin=now["admin"], before=original["admin"])
    (ROOT / f"compare-{week:02}.json").write_text(json.dumps(proof, indent=2))
    print("PHASE4_REPRODUCED", json.dumps(proof), flush=True)


if __name__ == "__main__":
    compare(int(sys.argv[1]))
