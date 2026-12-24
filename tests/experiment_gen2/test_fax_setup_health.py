"""Fresh Health after exact Draw; SQLite cold replay with no sporting runtime."""

from contextlib import closing

import pytest

from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthState,
)
from beta_engine.domain.run_revisions import canonical_json
from beta_engine.experiment_gen2.fax_neutral_setup import (
    audit_setup,
    confirm_fresh_opening_health,
    confirm_reviewed_prestart_draw,
    create_neutral_setup,
    preview_fresh_opening_health,
    preview_reviewed_prestart_draw,
)
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from tests.experiment_gen2.test_fax_neutral_setup import (
    _assert_fresh_without_orm,
    _owner,
    _position,
)
from tests.experiment_gen2.test_fax_setup_draw import _draw_source, _entry
from tests.experiment_gen2.test_fax_setup_prestart import _blob_count

HEALTH = "player_health_state"


def test_eighth_setup_health_is_identity_only_and_replays_cold(tmp_path):
    reviewed = _draw_source()
    request, _ = reviewed
    path = tmp_path / "health.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        with pytest.raises(
            G2ConflictError, match="requires the reviewed prestart Draw"
        ):
            preview_fresh_opening_health(
                store, **scope, expected_head=_position(created)
            )
        entry, _ = _entry(store, created, scope, reviewed)
        draw_args = dict(**scope, expected_head=_position(entry))
        draw_review = preview_reviewed_prestart_draw(store, **draw_args)
        draw = confirm_reviewed_prestart_draw(
            store,
            **draw_args,
            expected_review_fingerprint=draw_review["review_fingerprint"],
        )
        before = store.authenticated_lineage(**scope)
        parent = before[0][2]
        counts = store.revision_count(), _blob_count(store)
        options = dict(**scope, expected_head=_position(draw))
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            preview_fresh_opening_health(store, **draw_args)
        with pytest.raises(G2IntegrityError, match="another Run"):
            preview_fresh_opening_health(store, **(options | {"run_id": "foreign"}))
        store.db.execute("BEGIN")
        try:
            store.db.execute(
                "INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
                (
                    scope["branch_id"],
                    1,
                    draw["root"],
                    "draft-parent",
                    "draft-link",
                    b"x",
                ),
            )
            with pytest.raises(G2IntegrityError, match="Working Draft tail"):
                preview_fresh_opening_health(store, **options)
        finally:
            store.db.execute("ROLLBACK")
        review = preview_fresh_opening_health(store, **options)
        with pytest.raises(G2ConflictError, match="Health evidence changed"):
            confirm_fresh_opening_health(
                store, **options, expected_review_fingerprint="0" * 64
            )
        assert (store.revision_count(), _blob_count(store)) == counts
        saved = confirm_fresh_opening_health(
            store, **options, expected_review_fingerprint=review["review_fingerprint"]
        )
        assert (
            saved["steps"] == 7 and saved["phase"] == "fresh_opening_health_confirmed"
        )
        new = store.authenticated_lineage(**scope)
        assert new[1:] == before
        head = new[0][2]
        assert head["components"] == {**parent["components"], HEALTH: review[HEALTH]}
        assert head["tour_fingerprint"] is head["checkpoint_fingerprint"] is None
        health = store.get_json(head["components"][HEALTH])
        assert health["fingerprint"] == digest_text(canonical_json(health["states"]))
        (body,) = health["states"]
        state = CalendarInitialHealthState.model_validate_json(u_text(body))
        (life,) = store.get_json(parent["components"]["player_lifecycle"])["states"]
        assert state.fingerprint == review["health_fingerprint"]
        assert review["player_count"] == 1000
        assert [p.player_id for p in state.players] == [
            p["player_id"] for p in life["players"]
        ]
        assert not any(p.records or p.permanent_consequences for p in state.players)
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
    _assert_fresh_without_orm(path, scope, saved, timeout=100)

    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        # A rehash cannot turn a missing W1 baseline into a valid eighth action.
        del head["components"][HEALTH]
        raw = u_text(head)
        root = digest_text(raw)
        store.db.execute(
            "UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?",
            (root, raw, saved["head"]),
        )
        store.db.execute(
            "UPDATE l5_branches SET head_root=? WHERE branch_id=?",
            (root, scope["branch_id"]),
        )
        with pytest.raises(
            G2IntegrityError, match="opening Health differs from replay"
        ):
            audit_setup(store, **scope)
