"""Cold W1 cross-version verification. Use separate interpreters via verify.sh."""

import json
import sys
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()

from beta_engine.experiment_gen2 import portable
from tests.support.gen2_intake_check import (
    BASE_ROOTS,
    CHILD,
    _check_plan,
    _check_week,
    freeze,
)
from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, step


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def export(folder, mode, base=None):
    source = folder / "study.sqlite"
    archive = folder / (mode + ".zip")
    preview, write, opts = {
        "opening": (portable.preview_full_export, portable.export_full_archive, {}),
        "full": (portable.preview_full_export, portable.export_full_archive, {}),
        "custom": (portable.preview_custom_export, portable.export_custom_archive,
                   {"selected_branch_ids": [CHILD]}),
        "compact": (portable.preview_compact_snapshot, portable.export_compact_snapshot,
                    {"branch_id": base}),
    }[mode]
    before = checksum(source)
    proposal = preview(source, **opts)
    write(source, archive, **opts, expected_branch_heads=proposal["expected_branch_heads"],
          expected_archive_digest=proposal["archive_digest"])
    assert checksum(source) == before
    return proposal["archive_digest"]


def advance(rt, name):
    step(rt, "transition", name)
    rt.save("rev-" + name)


def state(rt):
    return [rt.head_id, rt.head_root, rt.cp_fp, rt.tour_fingerprint]


def produce(folder, version):
    folder.mkdir()
    new = version == "new"
    opening = freeze(folder, 4)
    assert (opening != BASE_ROOTS[4]) == new
    owner = json.loads((folder / "owners.json").read_text())
    run, base = owner["run_id"], owner["branch_id"]
    manifest = {"opening": export(folder, "opening")}
    heads = {}
    with closing(L5Store(folder / "study.sqlite", run_id=run)) as store:
        with closing(L5Runtime.open(store, run, base)) as rt:
            heads["opening"] = state(rt)
            plan, absent = _check_plan(rt, not new)
            assert len(absent) == (0 if new else 2)
            _check_week(rt, plan)
            rt.fork(CHILD, "fork-w1")
            advance(rt, "parent")
            heads[base] = state(rt)
        with closing(L5Runtime.open(store, run, base, pointer=CHILD)) as rt:
            advance(rt, "child")
            expected = _check_week(rt, plan)
            rt.restore("fork-w1", "back-to-opening")
        with closing(L5Runtime.open(store, run, base, pointer=CHILD)) as rt:
            assert rt.cp.week.ordinal == 0
            _check_week(rt, plan)
            advance(rt, "retry")
            assert _check_week(rt, plan) == expected
            heads[CHILD] = state(rt)
            assert list(store.branch_head(run, base)) == heads[base][:2]
    for mode in ("full", "custom", "compact"):
        manifest[mode] = export(folder, mode, base)
    result = {"version": version, "owner": owner, "manifest": manifest, "heads": heads}
    (folder / "manifest.json").write_text(json.dumps(result, indent=2))
    print("created", version, opening, manifest, flush=True)


def snapshot(folder):
    return {p.relative_to(folder): (checksum(p) if p.is_file() else None) for p in folder.rglob("*")}


def reject(folder, output):
    # The unmodified older reader must fail in semantic verification, before commit.
    output.mkdir()
    (output / "existing").write_bytes(b"untouched")
    before = snapshot(folder), snapshot(output)
    for mode in ("opening", "full", "custom", "compact"):
        archive = folder / (mode + ".zip")
        for action in ("validate", "import"):
            progress = []

            def record(stage, _current, _total, progress=progress):
                progress.append(stage)

            try:
                if action == "validate":
                    portable.validate_archive_file(archive, progress=record)
                else:
                    portable.import_standalone_archive(archive, output / "absent.sqlite", progress=record)
            except portable.PortableArchiveError as error:
                assert error.code == "corrupt_archive", error
                assert "Runtime verification of archive failed" in str(error), error
                causes = []
                while error:
                    causes.append(str(error))
                    error = error.__cause__ or error.__context__
                markers = [key for key in ("calendar_state.v5", "birth_event", "opening_intake")
                           if any(key in cause for cause in causes)]
                assert markers, causes
                print(mode, action, "refused", markers, flush=True)
            else:
                raise AssertionError(f"Unexpected acceptance of {mode}")
            assert progress and "committing" not in progress
            assert (snapshot(folder), snapshot(output)) == before


def check_pages(rt, owner, plan):
    from beta_engine.api.gen2_managed_history import saved_sport_history

    # Seek the original W1 while the imported alternate branch is at W2.
    by_id = {row["prospect_id"]: row["display_name"] for row in rt.source.records}
    original, w2 = owner["revision_id"], rt.head_id
    life = rt.history_at(0)[0]
    opening = sorted(pid for pid, when in plan.items() if when == 0)
    future = next(pid for pid, when in plan.items() if when == 1)
    later = next(pid for pid, when in plan.items() if when == 2)
    changes = rt.store.db.total_changes
    for revision in (original, w2, original):
        root = rt.head_root if revision == w2 else owner["root"]
        for pid in [*opening, future, later]:
            page = saved_sport_history(rt, revision, kind="players", query=pid)
            assert (page["revision_id"], page["root"], page["branch_id"]) == (revision, root, CHILD)
            visible = plan[pid] <= int(revision == w2)
            expected = {"player_id": pid, "display_name": by_id[pid]}
            assert page["rows"] == ([expected] if visible else [])
        if revision != original:
            continue
        for pid in opening:
            page = saved_sport_history(rt, original, kind="player-lifecycle", player_id=pid)
            coverage = page["lifecycle_coverage"]
            assert not page["rows"] and coverage["transition_count"] == 0
            assert coverage["opening_professional"] is (False if life.policy.requires_turn_pro else None)
            assert coverage["as_of"] == {"season_index": 0, "week": 1, "ordinal": 0}
            assert pid in {b.player_id for b in life.birth_event.births}
        try:
            saved_sport_history(rt, original, kind="player-lifecycle", player_id=future)
        except ValueError as error:
            assert "unavailable at this Saved position" in str(error)
        else:
            raise AssertionError("Future player visible at opening")
    assert rt.store.db.total_changes == changes


def check_branch(path, data, mode, pointer):
    owner = data["owner"]
    run, base = owner["run_id"], owner["branch_id"]
    old = data["version"] == "old"
    at_root = pointer == base and mode in ("opening", "custom")
    compact = mode == "compact"
    steps = 0 if (at_root or compact) else 2 if pointer == CHILD else 1
    proof = audit(path, run, pointer, steps)
    wanted = data["heads"]["opening" if at_root else pointer]
    with (closing(L5Store(path, run_id=run)) as store,
          closing(L5Runtime.open(store, run, base, pointer=pointer)) as rt):
        if compact:
            assert rt.head_id.startswith("compact-base-") and proof["audit"]["revisions"] == 0
            assert state(rt)[2:] == wanted[2:]
            origin = rt.header["change_summary"]["compact_snapshot_origin"]
            assert [origin["source_revision_id"], origin["source_root"]] == wanted[:2]
        else:
            assert state(rt) == wanted
            assert proof["revisions"][owner["revision_id"]]["root"] == owner["root"]
        plan, absent = _check_plan(rt, old)
        assert len(absent) == (2 if old else 0)
        _check_week(rt, plan)
        opening = rt.history_at(0)[0]
        assert opening.schema_version == "player_lifecycle_calendar_state." + ("v2" if old else "v5")
        command = rt.summary["facts"]["native_creation"]["command"]
        assert command.get("opening_intake") == (None if old else "opening_intake.v1")
        if pointer == CHILD and not compact:
            check_pages(rt, owner, plan)
        if compact:
            advance(rt, "continued")
            _check_week(rt, plan)
            saved = state(rt)
    if compact:
        assert audit(path, run, pointer, 1)["audit"]["revisions"] == 1
        with (closing(L5Store(path, run_id=run)) as store,
              closing(L5Runtime.open(store, run, base, pointer=pointer)) as rt):
            assert state(rt) == saved and rt.cp.week.ordinal == 2
            _check_week(rt, plan)


def consume(folder, output):
    output.mkdir()
    data = json.loads((folder / "manifest.json").read_text())
    before = snapshot(folder)
    base = data["owner"]["branch_id"]
    for mode, digest in data["manifest"].items():
        archive, target = folder / (mode + ".zip"), output / (mode + ".sqlite")
        assert portable.validate_archive_file(archive)["archive_digest"] == digest
        receipt = portable.import_standalone_archive(archive, target, expected_archive_digest=digest)
        pointers = {"opening": [base], "full": [base, CHILD], "custom": [base, CHILD], "compact": [base]}[mode]
        assert sorted(receipt["restored_branch_ids"]) == sorted(pointers)
        assert receipt["run_id"] == receipt["sporting_run_id"] == data["owner"]["run_id"]
        for pointer in pointers:
            check_branch(target, data, mode, pointer)
        assert snapshot(folder) == before
        print(data["version"], mode, "verified", len(pointers), "pointers", receipt["revision_count"], "revisions",
              flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    op, directory, option = sys.argv[1:]
    if op == "produce" and option in {"old", "new"}:
        produce(Path(directory), option)
    elif op in {"reject", "consume"}:
        {"reject": reject, "consume": consume}[op](Path(directory), Path(option))
    else:
        raise SystemExit("Use verify.sh")
