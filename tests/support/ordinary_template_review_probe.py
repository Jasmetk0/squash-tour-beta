"""Interoperate with the separately pinned review planner, without copying it."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from tests.api.test_gen2_ordinary_template_review import _fixture, _metadata


def invoke(planner, folder, data, refs=None, expected=0):
    source = folder / "metadata.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    args = ["node", planner, "plan" if refs is None else "compare", source]
    if refs is not None:
        references = folder / "references.json"
        references.write_text(json.dumps(refs), encoding="utf-8")
        args.append(references)
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE, timeout=30)
    assert result.returncode == expected
    return json.loads(result.stdout)


def verify(planner, folder):
    baseline = _metadata(*_fixture(27, policy_change=14))
    plan = invoke(planner, folder, baseline)
    assert plan["status"] == "REVIEW_METADATA_ONLY"
    assert len(plan["coverage"]) == 27 and not plan["unresolved"]
    assert all(r["expected"] == r["review_candidate"] == 2 for r in plan["coverage"])
    a, b = plan["template_packets"]
    ex, = plan["exception_packets"]
    assert len(a["payload"]["editions"]) == 28 and len(b["payload"]["editions"]) == 26
    assert ex["payload"]["template_packet_sha256"] == a["digest"]
    assert ex["payload"]["edition_id"] == "synthetic-2030-b"
    refs = [{"kind": p["payload"]["kind"], "digest": p["digest"]} for p in (a, b, ex)]
    result = invoke(planner, folder, baseline, refs)
    assert len(result["matching"]) == 3 and not result["missing"] and not result["stale_or_unknown"]
    shifted = _metadata(*_fixture(27, later_week=18, policy_change=14))
    changed = invoke(planner, folder, shifted, refs, expected=1)
    assert changed["matching"] == [refs[1]]
    assert len(changed["missing"]) == len(changed["stale_or_unknown"]) == 2
    print("Synthetic review only: years=27 editions=54 versions=2 exceptions=1 "
          "schedule_change_stale=2 unaffected=1")


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        verify(Path(sys.argv[1]), Path(temporary))
