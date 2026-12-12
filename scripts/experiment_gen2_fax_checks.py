"""Failure probes on the disposable L5 fixture. Compare both mirrors and the ledger."""

import contextlib
import hashlib
import json

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_draw import KEY, PACKAGE, SUBS, adoption_input
from beta_engine.experiment_gen2.fax_rows import SLOT
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.ledger import u_text


def state(rt):
    return (
        rt.tour_view(),
        rt.head_root,
        rt.draft_link,
        len(rt.pending),
        rt.state.model_dump_json(),
        rt.cp.model_dump_json(),
        canonical_hash(rt.mirror.capture()),
        canonical_hash(rt.payload["content"]),
        canonical_hash(rt.comp_texts),
        rt.store.db.total_changes,
        rt.store.revision_count(),
        tuple(rt.store.branch_head(rt.run_id, rt.pointer_id)),
        list(rt.store.db.execute("SELECT * FROM l5_drafts")),
    )


@contextlib.contextmanager
def refused(rt, reason, results, name):
    before = state(rt)
    try:
        yield
    except ValueError as exc:
        assert reason in str(exc), (name, reason, str(exc))
        results[name] = str(exc).splitlines()[0]
    else:
        raise AssertionError(f"Accepted invalid input {name}")
    assert before == state(rt), f"Failure mutated state for {name}"


def reject(driver):
    from experiment_gen2_fax_saved import command

    rt = driver.rt
    assert rt.cp.week.week == 12 and not rt.pending
    db = rt.store.db
    checksum = hashlib.sha256(db.serialize()).hexdigest()
    eid = rt.fax.ids(13)[0]
    _, source = adoption_input(rt, eid)
    data = source.model_dump(mode="json")
    cmd = command(rt, data, eid)
    preview = rt.preview(cmd)[0]
    request = {
        "command": cmd.model_dump(mode="json"),
        "explicit_confirmation": True,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
    }
    denied = {}
    for key in ("expected_saved_head", "expected_tour_fingerprint", "expected_checkpoint_fingerprint"):
        with refused(rt, "Stale", denied, key):
            rt.execute({**request, "command": {**request["command"], key: "0" * 64}})
    for name, changes, reason in (
        ("preview", {"expected_preview_fingerprint": "0" * 64}, "Stale FAX confirmation"),
        ("not-confirmed", {"explicit_confirmation": False}, "Explicit FAX confirmation"),
        ("ambiguous-confirmation", {"explicit_confirmation": 1}, "Explicit FAX confirmation"),
    ):
        with refused(rt, reason, denied, name):
            rt.execute({**request, **changes})
    for name, changes, reason in (
        ("wrong-source", {"source_plan_fingerprint": "0" * 64}, "differs from its authenticated source"),
        ("wrong-season", {"season": "2001/2002"}, "differs from its authenticated source"),
        ("wrong-edition", {"event_id": "FAX-ACCEPT-WT-002"}, "committed W12"),
        ("schedule", {"schedule": {**data["schedule"], "main": [4, 5, 6, 7, 9]}}, "authenticated source"),
        ("extra-authority", {"draw": {}}, "Extra inputs"),
    ):
        with refused(rt, reason, denied, name):
            rt.preview(command(rt, {**data, **changes}, eid))
    with refused(rt, "inherited", denied, "foreign-pointer"):
        rt.fork("foreign", "bad-fork")
    # Change an input AFTER a successful Preview. Execute must re-read every source.
    rows = rt.payload["content"][SLOT]
    for name, kind, key, value in (
        ("foreign-run", "draw_authorities", "run_id", "other-run"),
        ("foreign-branch", "draw_authorities", "branch_id", "other-branch"),
        ("changed-seed", "draw_inputs", "draw_seed", 0),
        ("mixed-ranking", "draw_inputs", "ranking_snapshot_fingerprint", rt.state.rankings[-1].fingerprint),
        ("changed-wc", "wild_card_authorities", "original_wild_card_player_ids", []),
    ):
        obj = rows[kind][0]
        saved = obj["payload_json"]
        try:
            obj["payload_json"] = u_text({**json.loads(saved), key: value})
            with refused(rt, "differs from its Saved revision", denied, name):
                rt.execute(request)
        finally:
            obj["payload_json"] = saved
    sub = rt.payload["content"][SUBS]["submissions"][-1]
    pid = sub["player_id"]
    try:
        sub["player_id"] = "absent"
        with refused(rt, "differs from its Saved revision", denied, "changed-applicant"):
            rt.execute(request)
    finally:
        sub["player_id"] = pid
    tr = next(t for t in rt.state.transitions if t.target_week.week == 5)
    prior = tr.public_event["announced_edition_ids"]
    try:
        tr.public_event["announced_edition_ids"] = []
        with refused(rt, "public FAX announcement", denied, "withdrawn-notice"):
            rt.execute(request)
    finally:
        tr.public_event["announced_edition_ids"] = prior
    manifest = rt.store.get_json(rt.header["components"][TOUR_KEY])
    rank = next(i for i, snap in enumerate(rt.state.rankings) if snap.week.week == 7)
    for name, digest, missing in (
        ("missing-cut", rt.header["components"][KEY], True),
        ("missing-draw", rt.header["components"][SLOT], True),
        ("damaged-draw", rt.header["components"][SLOT], False),
        ("damaged-applications", rt.header["components"][SUBS], False),
        ("damaged-package", rt.header["components"][PACKAGE], False),
        ("missing-w7", manifest["seqs"]["tour.rankings"]["window"][rank], True),
        ("damaged-step", rt.header["steps"][0], False),
    ):
        db.execute("BEGIN IMMEDIATE")
        try:
            sql = "DELETE FROM l5_blobs" if missing else "UPDATE l5_blobs SET body=X'00'"
            assert db.execute(sql + " WHERE digest=?", (digest,)).rowcount == 1
            with refused(rt, "is missing" if missing else "is truncated", denied, name):
                rt.execute(request)
        finally:
            db.execute("ROLLBACK")
    assert hashlib.sha256(db.serialize()).hexdigest() == checksum
    assert u_text(rt.preview(cmd)[0]) == u_text(preview)
    return {"unchanged_sqlite": checksum, "rejected": denied}
