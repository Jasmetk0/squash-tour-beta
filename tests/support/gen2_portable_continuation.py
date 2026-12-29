"""Cold continuation of a disposable Portable acceptance database in a new interpreter."""

import json
import sys
from contextlib import closing
from pathlib import Path

from tools.gen2_portable_cold_probe import require_clean_checkpoint, require_current_saved_head


def _snapshot(rt, prefix):
    return {
        f"{prefix}_week": rt.state.week.model_dump(mode="json"),
        f"{prefix}_tour_fp": rt.tour_fingerprint,
        f"{prefix}_cp_fp": rt.cp_fp,
        f"{prefix}_ranking_rows": [row.model_dump(mode="json") for row in rt.state.rankings[-1].rows],
    }


def _before(rt):
    return {
        **_snapshot(rt, "before"),
        "before_season_index": rt.state.week.season_index,
        "before_sealed_transitions": rt.windows["tour.transitions"].base,
        "before_sealed_rankings": rt.windows["tour.rankings"].base,
        "before_hot_rollovers": sorted({
            t.completed_week.season_index for t in rt.state.transitions
            if t.target_week.season_index > t.completed_week.season_index
        }),
    }


def _advance(rt, revision_id):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand

    command = CalendarTourCommand(
        action="transition", command_id="e2e-cont-next-week", edition_id=None,
        expected_saved_head=rt.head_id, expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint, seed=777,
        operator_label="E2E", audit_reason="Post-import E2E continuation", data={},
    )
    preview = rt.preview_payload(command)
    rt.execute({
        "command": command.model_dump(mode="json"),
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    saved = rt.save(revision_id)
    latest = rt.lifecycle[max(rt.lifecycle)]
    return {
        "saved_head": saved["revision_id"],
        "saved_root": saved["root"],
        **_snapshot(rt, "after"),
        "after_players": [player.model_dump(mode="json") for player in latest.players],
    }


def _replay(store, run_id, pointer, head):
    from beta_engine.experiment_gen2.l5audit import replay_audit

    report = replay_audit(store, run_id, pointer, from_anchor=False)
    if report["anchor"] != "not-used" or report["head"] != head[0]:
        raise RuntimeError("Independent replay did not reach the requested HEAD")
    if tuple(store.branch_head(run_id, pointer)) != tuple(head):
        raise RuntimeError("Branch HEAD differs from the expected revision and root")
    return report


def _continue(store, run_id, pointer, revision_id):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    head = store.branch_head(run_id, pointer)
    header = store.read_header(run_id, *head)
    sporting = header.get("sporting_branch_id", header["branch_id"])
    pre = _replay(store, run_id, pointer, head)
    checkpoint = audit_checkpoint(store, run_id, *head)
    with closing(L5Runtime.open(store, run_id, sporting, pointer=pointer, semantic=True)) as rt:
        require_clean_checkpoint(rt, pointer, head, checkpoint)
        before = _before(rt)
        require_current_saved_head(store, run_id, pointer, head)
        after = _advance(rt, revision_id)
    saved_head = after["saved_head"], after["saved_root"]
    post = _replay(store, run_id, pointer, saved_head)
    require_current_saved_head(store, run_id, pointer, saved_head)
    if post["started_at"] != pre["started_at"] or post["revisions"] != pre["revisions"] + 1:
        raise RuntimeError("Continuation did not extend the replayed lineage by one revision")
    return {
        "root_kind": header["kind"],
        "pre_audit": pre,
        "cp_audit_events": checkpoint["events"],
        **before,
        **after,
        "post_audit": post,
    }


def main(database, run_id, pointer, revision_id):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    path = Path(database)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected a disposable acceptance database")
    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store

    with closing(L5Store(path, run_id=run_id)) as store:
        report = _continue(store, run_id, pointer, revision_id)
    print(json.dumps(report))


if __name__ == "__main__":
    main(*sys.argv[1:])
