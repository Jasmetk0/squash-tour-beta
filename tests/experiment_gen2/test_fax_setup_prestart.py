"""Actual guarded SQLite prestart History write/replay, no playable state."""

from contextlib import closing

import pytest

from beta_engine.application.fax_opening_history import CALENDAR, HISTORY
from beta_engine.application.fax_prestart_history_proposal import FaxTimingReview
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.run_packages import PackageEntity
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.domain.tournaments.prestart_entry import BINDING
from beta_engine.experiment_gen2.fax_neutral_setup import (
    audit_setup,
    confirm_reviewed_prestart_entry,
    create_neutral_setup,
    generate_reviewed_population,
    install_reviewed_packages,
    install_reviewed_prestart_history,
    prepare_prestart_review_fingerprint,
    preview_reviewed_prestart_entry,
)
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from tests.experiment_gen2.test_fax_neutral_setup import (
    _admit,
    _assert_fresh_without_orm,
    _owner,
    _position,
)
from tests.experiment_gen2.test_fax_neutral_setup import reviewed as reviewed_fixture
from tests.experiment_gen2.test_fax_setup_population import _population_source


def _prestart_source():
    reviewed = _population_source(reviewed_fixture.__wrapped__())
    _, source = reviewed
    calendar = source.calendar_adapter.build_document.return_value
    metadata = PackageEntity(
        source_entity_id="calendar.metadata",
        entity_kind="calendar.metadata.v1",
        scope="season_calendar",
        payload={
            "season": "2000/2001",
            "metadata": None,
            "validation_warnings": [],
            "validation_errors": [],
        },
    )
    source.calendar_adapter.build_document.return_value = calendar.model_copy(
        update={"entities": (metadata, *calendar.entities)}
    )
    return reviewed


def _reviews(request):
    return {
        eid: FaxTimingReview(
            command_id=f"prepare-{eid}",
            operator_label="Local review",
            audit_reason="Use the explicitly reviewed W1 plan",
        )
        for eid in request.opening_plan["edition_ids"]
    }


def _blob_count(store):
    return store.db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]


def test_w1_prestart_is_explicit_owned_history_and_replays_cold(tmp_path):
    reviewed = _prestart_source()
    request, _ = reviewed
    reviews = _reviews(request)
    tuning = EntryTuningConfig()
    expected = prepare_prestart_review_fingerprint(tuning, reviews)
    path = tmp_path / "prestart.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        options = dict(
            **scope,
            timing_reviews=reviews,
            tuning=tuning,
            expected_review_fingerprint=expected,
        )
        with pytest.raises(G2ConflictError, match="requires the v87 Population"):
            install_reviewed_prestart_history(
                store, expected_head=_position(created), **options
            )
        source = _admit(store, created, reviewed)
        packages = install_reviewed_packages(
            store, **scope, expected_head=_position(source)
        )
        population = generate_reviewed_population(
            store, **scope, expected_head=_position(packages)
        )
        chain = store.authenticated_lineage(**scope)
        before = store.revision_count(), _blob_count(store)
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            install_reviewed_prestart_history(
                store, expected_head=_position(packages), **options
            )
        with pytest.raises(G2IntegrityError, match="another Run"):
            install_reviewed_prestart_history(
                store,
                expected_head=_position(population),
                **{**options, "run_id": "foreign"},
            )
        store.db.execute("BEGIN")
        try:
            store.db.execute(
                "INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
                (
                    scope["branch_id"],
                    1,
                    population["root"],
                    "draft-parent",
                    "draft-link",
                    b"fixture",
                ),
            )
            with pytest.raises(G2IntegrityError, match="Working Draft tail"):
                install_reviewed_prestart_history(
                    store, expected_head=_position(population), **options
                )
        finally:
            store.db.execute("ROLLBACK")
        assert (store.revision_count(), _blob_count(store)) == before

        saved = install_reviewed_prestart_history(
            store, expected_head=_position(population), **options
        )
        assert (
            saved["steps"] == 4
            and saved["phase"] == "reviewed_prestart_history_installed"
        )
        all_headers = store.authenticated_lineage(**scope)
        assert all_headers[1:] == chain
        head, prior = all_headers[0][2], chain[0][2]
        key = RUN_PACKAGE_COMPONENT_KEY
        assert head["components"] == {
            **prior["components"],
            key: head["components"][key],
        }
        assert head["components"][key] != prior["components"][key]
        assert head["tour_fingerprint"] is head["checkpoint_fingerprint"] is None
        component = store.get_json(head["components"][key])
        state = load_saved_run_package_state({"content": {key: component}}, **scope)
        assert {version.package_id for version in state.package_versions} == {
            request.world_package_id,
            CALENDAR,
            HISTORY,
        }
        assert any(row.source_package_id == HISTORY for row in state.entities)
        edited = {
            row.source_entity_id: row
            for row in state.entities
            if row.provenance == "manual"
        }
        assert set(edited) == set(request.opening_plan["edition_ids"])
        assert all(
            BINDING in row.payload["event_level_overrides"] for row in edited.values()
        )
        receipt = store.get_json(head["steps"][0])
        assert receipt["review_inputs"] == expected
        review = store.get_json(expected)
        assert review["tuning"]["state"] == tuning.model_dump(mode="json")
        assert review["timing_reviews"]["state"] == {
            eid: item.model_dump(mode="json") for eid, item in reviews.items()
        }
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
    _assert_fresh_without_orm(path, scope, saved, timeout=60)

    # Replace the experiment's final component reference with the valid but
    # pre-History PackageState. A bound content hash alone is insufficient.
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        head["components"][key] = prior["components"][key]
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
            G2IntegrityError, match="prestart History installation differs from replay"
        ):
            audit_setup(store, **scope)


@pytest.mark.parametrize(
    "changed", ["untyped", "coerced", "nan", "wrong_hash", "untyped_review"]
)
def test_w1_review_schema_errors_are_noop_before_any_save(tmp_path, changed):
    request, _ = reviewed_fixture.__wrapped__()
    reviews = _reviews(request)
    tuning = EntryTuningConfig()
    expected = prepare_prestart_review_fingerprint(tuning, reviews)
    if changed == "untyped":
        tuning = tuning.model_dump(mode="json")
    elif changed == "coerced":
        tuning = tuning.model_copy(update={"withdrawal_placeholder_slots": "1"})
    elif changed == "nan":
        tuning = tuning.model_copy(update={"travel_weight": float("nan")})
    elif changed == "wrong_hash":
        expected = "0" * 64
    else:
        reviews = {eid: value.model_dump(mode="json") for eid, value in reviews.items()}
    path = tmp_path / "prestart.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        before = store.revision_count(), _blob_count(store)
        with pytest.raises(ValueError):
            install_reviewed_prestart_history(
                store,
                **scope,
                expected_head=_position(created),
                tuning=tuning,
                timing_reviews=reviews,
                expected_review_fingerprint=expected,
            )
        assert (store.revision_count(), _blob_count(store)) == before


def test_complete_entry_review_save_and_cold_replay(tmp_path):
    reviewed = _prestart_source()
    request, _ = reviewed
    reviews, tuning = _reviews(request), EntryTuningConfig()
    path = tmp_path / "entry.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        source = _admit(store, created, reviewed)
        packages = install_reviewed_packages(
            store, **scope, expected_head=_position(source)
        )
        population = generate_reviewed_population(
            store, **scope, expected_head=_position(packages)
        )
        with pytest.raises(G2ConflictError, match="requires the prestart History"):
            preview_reviewed_prestart_entry(
                store, **scope, expected_head=_position(population)
            )
        history = install_reviewed_prestart_history(
            store,
            **scope,
            expected_head=_position(population),
            tuning=tuning,
            timing_reviews=reviews,
            expected_review_fingerprint=prepare_prestart_review_fingerprint(
                tuning, reviews
            ),
        )
        chain = store.authenticated_lineage(**scope)
        before = store.revision_count(), _blob_count(store)
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            preview_reviewed_prestart_entry(
                store, **scope, expected_head=_position(population)
            )
        with pytest.raises(G2IntegrityError, match="another Run"):
            preview_reviewed_prestart_entry(
                store,
                **{**scope, "run_id": "foreign"},
                expected_head=_position(history),
            )
        options = dict(**scope, expected_head=_position(history))
        store.db.execute("BEGIN")
        try:
            store.db.execute(
                "INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
                (
                    scope["branch_id"],
                    1,
                    history["root"],
                    "draft-parent",
                    "draft-link",
                    b"x",
                ),
            )
            with pytest.raises(G2IntegrityError, match="Working Draft tail"):
                preview_reviewed_prestart_entry(store, **options)
        finally:
            store.db.execute("ROLLBACK")
        review = preview_reviewed_prestart_entry(store, **options)
        assert review["slots"] > 0 and review["verdicts"] > 0
        assert review == preview_reviewed_prestart_entry(store, **options)
        assert len(review["components"]) == 4
        with pytest.raises(G2ConflictError, match="evidence changed"):
            confirm_reviewed_prestart_entry(
                store, **options, expected_review_fingerprint="0" * 64
            )
        assert (store.revision_count(), _blob_count(store)) == before
        saved = confirm_reviewed_prestart_entry(
            store, **options, expected_review_fingerprint=review["review_fingerprint"]
        )
        assert saved["steps"] == 5
        assert saved["phase"] == "reviewed_prestart_entry_confirmed"
        new_chain = store.authenticated_lineage(**scope)
        assert new_chain[1:] == chain
        head = new_chain[0][2]
        assert head["components"] == {
            **chain[0][2]["components"],
            **review["components"],
        }
        assert head["tour_fingerprint"] is head["checkpoint_fingerprint"] is None
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
    _assert_fresh_without_orm(path, scope, saved, timeout=100)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        # A correctly hashed replacement cannot remove a required evidence component.
        removed = next(
            key for key in review["components"] if key != RUN_PACKAGE_COMPONENT_KEY
        )
        del head["components"][removed]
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
            G2IntegrityError, match="prestart Entry differs from replay"
        ):
            audit_setup(store, **scope)
