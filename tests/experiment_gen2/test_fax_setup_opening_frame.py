"""One real reviewed synthetic Draw chain, staged W1 frame and cold rejection controls."""

import subprocess
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2.fax_neutral_setup import (
    audit_setup,
    confirm_fresh_opening_health,
    confirm_reviewed_opening_frame,
    confirm_reviewed_prestart_draw,
    create_neutral_setup,
    preview_fresh_opening_health,
    preview_reviewed_opening_frame,
    preview_reviewed_prestart_draw,
)
from beta_engine.experiment_gen2.l5store import FAX_SETUP_OPENING_FRAME, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.experiment_gen2.test_fax_neutral_setup import _owner, _position
from tests.experiment_gen2.test_fax_setup_draw import _draw_source, _entry


@pytest.mark.smoke
def test_reviewed_opening_is_an_atomic_inert_child_and_replays_read_only(tmp_path):
    # The internal L5 profile has to be chosen before importing ledger runtime.
    subprocess.run(
        [sys.executable, "-m", __name__, str(tmp_path)], check=True, timeout=300
    )


def _assert_reviewed_opening(tmp_path):
    reviewed = _draw_source()
    path = tmp_path / "opening.sqlite"
    created = create_neutral_setup(path, display_name=reviewed[0].display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        with pytest.raises(G2ConflictError, match="requires the reviewed fresh Health"):
            preview_reviewed_opening_frame(
                store, **scope, expected_head=_position(created)
            )
        entry, _ = _entry(store, created, scope, reviewed)
        args = dict(**scope, expected_head=_position(entry))
        draw = confirm_reviewed_prestart_draw(
            store,
            **args,
            expected_review_fingerprint=preview_reviewed_prestart_draw(store, **args)[
                "review_fingerprint"
            ],
        )
        args = dict(**scope, expected_head=_position(draw))
        health = confirm_fresh_opening_health(
            store,
            **args,
            expected_review_fingerprint=preview_fresh_opening_health(store, **args)[
                "review_fingerprint"
            ],
        )
    _assert_saved_opening(path, scope, health)


@patch(
    "beta_engine.experiment_gen2.runtime_l5._Mirror",
    side_effect=AssertionError("unexpected stock mirror"),
)
def _assert_saved_opening(path, scope, health, _mirror):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import G2Unsupported, L5Runtime

    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        before = store.db.execute(
            "SELECT * FROM l5_revisions ORDER BY sequence"
        ).fetchall()
        before_index = store.db.execute("SELECT * FROM l5_index").fetchall()
        args = dict(**scope, expected_head=_position(health))
        store.db.execute("PRAGMA query_only=ON")
        review = preview_reviewed_opening_frame(store, **args)
        store.db.execute("PRAGMA query_only=OFF")
        assert review["game_count"] == 0 and review["player_count"] == 1000
        assert review["expected_parent"] == list(_position(health))
        with pytest.raises(G2ConflictError, match="opening frame evidence changed"):
            confirm_reviewed_opening_frame(
                store, **args, expected_review_fingerprint="0" * 64
            )
        assert store.revision_count() == 8 and store.branch_head(**scope) == _position(
            health
        )
        saved = confirm_reviewed_opening_frame(
            store, **args, expected_review_fingerprint=review["review_fingerprint"]
        )
        assert (
            store.db.execute("SELECT * FROM l5_revisions ORDER BY sequence").fetchall()[
                :-1
            ]
            == before
        )
        assert store.db.execute("SELECT * FROM l5_index").fetchall() == before_index
        assert saved["steps"] == 8 and saved["head"] == review["revision_id"]
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            preview_reviewed_opening_frame(store, **args)
        header = store.read_header(scope["run_id"], *_position(saved))
        assert header["kind"] == FAX_SETUP_OPENING_FRAME
        assert (header["parent_revision_id"], header["parent_root"]) == _position(
            health
        )
        assert header["checkpoint_fingerprint"] == review["checkpoint_fingerprint"]
        assert header["tour_fingerprint"] == review["tour_fingerprint"]
        cp_digest = header["components"]["calendar_player_sporting_checkpoint"]
        cp_manifest = store.get_json(cp_digest)
        assert cp_manifest["seqs"]["cp.events"]["count"] == 0
        cp_root = store.get_json(cp_manifest["root_cp"])
        assert cp_root["schema_version"] == "fax_sporting_root.v1"
        assert cp_root["source_saved_head"] == health["head"]
        tour_manifest = store.get_json(header["components"]["calendar_tour_authority"])
        assert tour_manifest["frame"]["competition_root_saved_head"] == saved["head"]
        assert "native_creation" not in header["change_summary"]
        assert "migrated_from" not in header["change_summary"]

    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        store.db.execute("PRAGMA query_only=ON")
        before_changes = store.db.total_changes
        replayed = replay_audit(store, **scope)
        assert all(replayed[key] == value for key, value in saved.items())
        assert store.db.total_changes == before_changes and not store.db.in_transaction
        with pytest.raises(G2Unsupported, match="no verified sporting activation"):
            L5Runtime.open(store, **scope)
        store.db.execute("PRAGMA query_only=OFF")
        # Corrupt a physical sporting-root blob, not a component/summary at the header.
        store.db.execute("BEGIN")
        try:
            store.db.execute(
                "UPDATE l5_blobs SET body=? WHERE digest=?",
                (b"not a zlib blob", cp_manifest["root_cp"]),
            )
            with pytest.raises(G2IntegrityError, match="does not inflate"):
                audit_setup(store, **scope, expected_head=_position(saved))
        finally:
            store.db.execute("ROLLBACK")


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    _assert_reviewed_opening(Path(sys.argv[1]))
