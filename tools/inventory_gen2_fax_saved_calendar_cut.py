"""Read-only inventory of admitted package rows, never proof that a Draw may play."""

import argparse
import json
from collections import Counter
from contextlib import closing
from pathlib import Path

from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.application.fax_opening_history import CALENDAR, HISTORY
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.l5store import L5Store
from tools.audit_gen2_fax_saved_pilot import _closed_digest

_KINDS = {
    (HISTORY, "prestart_public_announcement.v1"): "announcement",
    (HISTORY, "prestart_participation.v1"): "participation",
    (DRAWS, "fax_following_field.v1"): "following_field",
    (DRAWS, "fax_opening_draw.v1"): "opening_draw",
}


def _inventory(state, first_week, last_week):
    events = {}
    counts = {}
    untouched = {}
    for entity in state.entities:
        payload = entity.payload
        key = entity.source_package_id, entity.entity_kind
        if key == (CALENDAR, "calendar.event.v1"):
            week = payload.get("start_season_week")
            edition = entity.source_entity_id
            if (type(week) is not int or week < 1
                    or payload.get("event_id") != edition or edition in events):
                raise ValueError("Unexpected owned FAX Calendar entity")
            if first_week <= week <= last_week:
                events[edition] = {
                    "edition_id": edition,
                    "week": week,
                    "category": payload["category"],
                    "main_draw_size": payload["main_draw_size"],
                    "qualification_draw_size": payload["qualification_draw_size"],
                    "calendar_row_origin": (
                        "untouched-source"
                        if (entity.provenance == "package"
                            and entity.content_fingerprint == entity.source_baseline_fingerprint)
                        else "saved-run-overlay"
                    ),
                }
        elif key in _KINDS:
            edition = payload.get("event_id")
            if edition is None and key == (DRAWS, "fax_opening_draw.v1"):
                # The existing original pair names the identity in its own
                # source record ID instead of carrying a following-field ID.
                edition = entity.source_entity_id.removeprefix("draw-")
            if not isinstance(edition, str) or not edition:
                raise ValueError("FAX evidence entry does not identify an Edition")
            if key[0] == HISTORY and (
                payload.get("run_id"), payload.get("branch_id")
            ) != (state.run_id, state.branch_id):
                raise ValueError("Foreign FAX Entry evidence owner")
            counts.setdefault(edition, Counter())[_KINDS[key]] += 1
            if (entity.provenance == "package"
                    and entity.content_fingerprint == entity.source_baseline_fingerprint):
                untouched.setdefault(edition, Counter())[_KINDS[key]] += 1
    for event_id, value in events.items():
        found = counts.get(event_id, {})
        value["saved_row_counts"] = {key: found.get(key, 0) for key in _KINDS.values()}
        value["untouched_source_row_counts"] = {key: untouched.get(event_id, {}).get(key, 0) for key in _KINDS.values()}
        value["no_listed_sporting_package_rows"] = not found
    return sorted(events.values(), key=lambda event: (event["week"], event["edition_id"]))


def inventory(source, review, digest, first_week, last_week):
    if not 1 <= first_week <= last_week <= 80:
        raise ValueError("Choose a bounded week range in the existing FAX Calendar")
    if source.is_symlink() or _closed_digest(source) != digest:
        raise ValueError("Inventory requires the exact reviewed closed primary")
    source = source.resolve(strict=True)
    identity = source.stat()
    with closing(L5Store.inspection_reader(
        source, review.run_id, (identity.st_dev, identity.st_ino), immutable=True,
    )) as store:
        store.db.execute("PRAGMA query_only=ON")
        head = review.verify(store)
        header = store.read_header(review.run_id, *head)
        contents = {RUN_PACKAGE_COMPONENT_KEY: store.get_json(header["components"][RUN_PACKAGE_COMPONENT_KEY])}
        state = load_saved_run_package_state(
            {"content": contents}, run_id=review.run_id, branch_id=review.branch_id,
        )
        events = _inventory(state, first_week, last_week)
        store.assert_same_file()
    if _closed_digest(source) != digest:
        raise ValueError("Inventory source changed during inspection")
    return {
        "schema_version": "gen2_fax_saved_calendar_row_inventory.v1",
        "source_sha256": digest, "saved_head": head[0], "saved_root": head[1],
        "sporting_replay_performed": False, "grants_play_authority": False,
        "package_rows": events,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--first-week", required=True, type=int)
    parser.add_argument("--last-week", required=True, type=int)
    args = parser.parse_args()
    pinned = FaxW3AdminReview.model_validate_json(args.review.read_bytes())
    print(json.dumps(inventory(args.db, pinned, args.sha256, args.first_week, args.last_week), sort_keys=True))
