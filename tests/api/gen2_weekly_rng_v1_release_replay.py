"""Cross-release witness from a real default-v1 Saved Tour, checks sealed bytes before testing on a copy."""

import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from tests.api.test_gen2_admin_restore import _path, _restore
from tests.api.test_gen2_native_sporting import EVENT, _head, _package, _save, _step
from tests.api.test_gen2_weekly_rng_lineage import _fork, _sha, _sports
from tests.support.gen2_http import call, invoke, serve_process


def _env(code):
    result = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONPATH": str(code / "src")}
    for key in ("SQUASH_GEN1_DATABASE_URL", "SQUASH_GEN2_CPP_CANONICAL", "SQUASH_GEN2_READ_V2"):
        result.pop(key, None)
    return result


def _cli(env, *args):
    return json.loads(subprocess.check_output(invoke(*args), env=env, text=True, timeout=120))


def run(output, base, candidate):
    assert base != candidate
    output.mkdir(exist_ok=False, mode=0o700)
    started = time.monotonic()
    path = output / "pre-opt-in-v1.sqlite"
    source = output / "canonical-competition.json"
    pack = _package()
    source.write_text(json.dumps(pack), encoding="utf-8")
    edition = pack["entities"][0]["payload"]
    create = (
        "create", path, "--name", "Generated pre-opt-in v1 release replay",
        "--world", "official_fax_world", "--players", "8", "--seed", "802",
        "--year", "2030", "--edition-package", source,
    )
    old_env, new_env = _env(base), _env(candidate)
    old_preview = _cli(old_env, *create)
    default = _cli(new_env, *create)
    assert default["command"]["weekly_rng"] == "logical-week.v2"
    assert default["preview_fingerprint"] != old_preview["preview_fingerprint"]
    new_preview = _cli(new_env, *create, "--weekly-rng", "checkpoint.v1")
    assert old_preview == new_preview and "weekly_rng" not in old_preview["command"]
    created = _cli(old_env, *create, "--confirm", old_preview["preview_fingerprint"])
    run_id, branch = created["run_id"], created["branch_id"]
    owner = ("--run", run_id, "--branch", branch)
    route = f"/admin/runs/{run_id}/branches/{branch}/calendar-tour"
    with serve_process(path, *owner, env=old_env) as (origin, _, __):
        url = origin + route
        _step(url, "create-edition", "v1-creation", data=edition)
        _save(url)
        _step(url, "transition", "v1-open-week-2")
        _save(url)
        _step(url, "transition", "v1-open-week-3")
        live = _save(url)
        _step(url, "submit", "v1-submit", edition_id=EVENT,
              data={"player_ids": [player["player_id"] for player in live["players"][:4]]})
        _step(url, "approve", "v1-approve", edition_id=EVENT)
        _step(url, "draw", "v1-draw", edition_id=EVENT)
        _save(url)
        _step(url, "next-slot", "v1-semifinals")
        _step(url, "next-slot", "v1-final")
        _save(url)
        _step(url, "confirm-result", "v1-confirm", edition_id=EVENT)
        _save(url)
        before_publish = _head(path, branch)[0]
        _step(url, "transition", "v1-publish")
        published = _save(url)
    saved_head = _head(path, branch)
    sealed = _sha(path)
    with serve_process(path, *owner, env=new_env) as (origin, _, __):
        opened = call("GET", origin + route, 200)
        for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "saved_head_revision_id"):
            assert opened[key] == published[key], key
        assert _sports(opened) == _sports(published)
    replay = _cli(new_env, "audit", path, *owner)
    assert replay["head"] == saved_head[0] and replay["started_at"] == created["revision_id"]
    assert replay["anchor"] == "not-used" and replay["steps"] == 10
    assert _head(path, branch) == saved_head and _sha(path) == sealed
    matches = opened["edition_evidence"][EVENT]["matches"]
    assert len(matches) == 3 and all(match["rally_count"] > 0 for match in matches)
    # Keep the original file sealed. Exercise writes only on a disposable copy.
    copy = output / "v1-fork.sqlite"
    shutil.copyfile(path, copy)
    child = "v1-release-child"
    _fork(copy, run_id, branch, saved_head[0], child)
    child_owner = ("--run", run_id, "--branch", child)
    with serve_process(copy, *child_owner, env=new_env) as (origin, _, __):
        url = origin + f"/admin/runs/{run_id}/branches/{child}/calendar-tour"
        assert _sports(call("GET", url, 200)) == _sports(published)
        review = call("GET", _path(url, before_publish) + "/restore-preflight", 200)
        assert review["can_restore"]
        restored = _restore(url, before_publish, review)
        assert call("GET", url, 200)["saved_head_revision_id"] == restored
        _step(url, "transition", "v1-child-publish")
        _save(url)
    assert _head(copy, branch) == saved_head and _sha(path) == sealed
    child_audit = _cli(new_env, "audit", copy, *child_owner)
    assert child_audit["head"] == _head(copy, child)[0]
    assert child_audit["anchor"] == "not-used"
    return {
        "fork_replay": child_audit,
        "input_sha256": sealed, "bytes": path.stat().st_size,
        "saved_head": saved_head[0], "saved_root": saved_head[1],
        "replay": replay, "matches": len(matches),
        "rallies": sum(match["rally_count"] for match in matches),
        "elapsed_s": round(time.monotonic() - started, 3),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), args.base.resolve(strict=True),
                         args.candidate.resolve(strict=True)), sort_keys=True))
