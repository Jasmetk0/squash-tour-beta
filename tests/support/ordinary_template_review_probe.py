"""Interoperate with the separately pinned review planner, without copying it."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

from tests.api.test_gen2_ordinary_template_finals_review import _case as finals_case
from tests.api.test_gen2_ordinary_template_finals_review import _metadata as finals_metadata
from tests.api.test_gen2_ordinary_template_finals_review import _revise_feeder
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_package import binding
from tests.api.test_gen2_ordinary_template_review import COMPILER, _fixture, _metadata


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


def _revised_award(item):
    current = item.components.award_template
    top, *rest = current.main_awards
    revised = current.model_copy(update={
        "revision": 2, "main_awards": (top.model_copy(update={"points": 101}), *rest),
    })
    parts = item.components.model_copy(update={"award_template": revised})
    return item.model_copy(update={"components": parts, "binding": binding(parts, item.source.witness)})


def _also_check_revisions(planner, folder, refs):
    request, scope, reviews = _fixture(27, policy_change=14)
    changed = tuple(_revised_award(item) if i < 28 else item
                    for i, item in enumerate(request.editions))
    award = _metadata(request.model_copy(update={"editions": changed}), scope, reviews)
    first, second, *rest = reviews
    exception = second.exceptions[0].model_copy(update={"change": b"revised alternate venue proposal"})
    amended = second.model_copy(update={"exceptions": (exception,)})
    exceptions = _metadata(request, scope, (first, amended, *rest))
    for variant in (award, exceptions):
        result = invoke(planner, folder, variant, refs, expected=1)
        assert result["matching"] == [refs[1]]
        assert len(result["stale_or_unknown"]) == len(result["missing"]) == 2
    compiler = _metadata(request, scope, reviews, artifact=COMPILER + b"\n")
    result = invoke(planner, folder, compiler, refs, expected=1)
    assert not result["matching"] and len(result["missing"]) == 3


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
    _also_check_revisions(planner, folder, refs)
    print("Synthetic review only: years=27 editions=54 versions=2 exceptions=1 "
          "schedule_stale=2 award_stale=2 exception_stale=2 compiler_stale=3")


def verify_finals(planner, folder):
    request, scope, reviews = finals_case(distinct_versions=True)
    baseline = finals_metadata(request, scope, reviews)
    plan = invoke(planner, folder, baseline)
    assert plan["status"] == "REVIEW_METADATA_ONLY"
    assert len(plan["coverage"]) == 2 and not plan["unresolved"]
    a, b = plan["template_packets"]
    ex, = plan["exception_packets"]
    refs = [{"kind": p["payload"]["kind"], "digest": p["digest"]} for p in (a, b, ex)]
    result = invoke(planner, folder, baseline, refs)
    assert len(result["matching"]) == 3 and not result["missing"] and not result["stale_or_unknown"]
    changed = finals_metadata(_revise_feeder(request, points_change=0), scope, reviews)
    stale = invoke(planner, folder, changed, refs, expected=1)
    assert stale["matching"] == [refs[1]]
    assert len(stale["missing"]) == len(stale["stale_or_unknown"]) == 2
    print("Synthetic Finals review only: years=2 reservations=2 feeder_revision_stale=2 unaffected=1")


def verify_legacy_ordinary_packets(path):
    old = runpy.run_path(str(path))["native_template_review_input"]
    request, scope, reviews = _fixture(27, policy_change=14)
    prior = old(request, compile_native_template_package(request), scope=scope, reviews=reviews, compiler=COMPILER)
    current = _metadata(request, scope, reviews)
    assert json.dumps(prior, sort_keys=True) == json.dumps(current, sort_keys=True)
    print("Ordinary review packet metadata identical to the exact earlier implementation across 54 bindings")


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        verify(Path(sys.argv[1]), Path(temporary))
        verify_finals(Path(sys.argv[1]), Path(temporary))
        if len(sys.argv) > 2:
            verify_legacy_ordinary_packets(Path(sys.argv[2]))
