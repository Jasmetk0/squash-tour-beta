"""Fresh SQLite witness for a Draw Package that does not activate sport."""

from contextlib import closing

import pytest

from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    bracket_capacity,
    build_fax_reference_bracket_topology,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.experiment_gen2.fax_neutral_setup import (
    audit_setup,
    confirm_reviewed_prestart_draw,
    confirm_reviewed_prestart_entry,
    create_neutral_setup,
    generate_reviewed_population,
    install_reviewed_packages,
    install_reviewed_prestart_history,
    prepare_prestart_review_fingerprint,
    preview_reviewed_prestart_draw,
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
from tests.experiment_gen2.test_fax_setup_prestart import (
    _blob_count,
    _prestart_source,
    _reviews,
)


def _draw_source():
    request, service = _prestart_source()
    calendar = service.calendar_adapter.build_document.return_value
    opening = set(request.opening_plan["edition_ids"])
    entities = []
    for row in calendar.entities:
        if row.source_entity_id in opening:
            size = row.payload["main_draw_size"]
            payload = row.payload | {
                "is_world_tour": True,
                "byes": bracket_capacity(size) - size,
                "wild_cards": 2,
                "event_level_overrides": {
                    **row.payload.get("event_level_overrides", {}),
                    "pre_alpha_release_fixture": True,
                },
            }
            event = SeasonCalendarEvent.model_validate(payload)
            topology = build_fax_reference_bracket_topology(
                event.model_copy(update={"calendar_fingerprint": "0" * 64})
            )
            points = dict(payload["ranking_points_table"])
            for stage in (
                *event.missing_required_point_stages,
                *topology.ranked_point_stages,
            ):
                points.setdefault(stage, 17)  # synthetic point table, not a FAX ruling
            payload["ranking_points_table"] = points
            row = row.model_copy(update={"payload": payload})
        entities.append(row)
    fingerprint = canonical_hash([row.model_dump(mode="json") for row in entities])
    service.calendar_adapter.build_document.return_value = calendar.model_copy(
        update={
            "entities": tuple(
                row.model_copy(
                    update={
                        "payload": row.payload | {"calendar_fingerprint": fingerprint}
                    }
                )
                if row.source_entity_id in opening
                else row
                for row in entities
            )
        }
    )
    for row in service.calendar_adapter.build_document.return_value.entities:
        if row.source_entity_id in opening:
            build_fax_reference_bracket_topology(
                SeasonCalendarEvent.model_validate(row.payload)
            )
    preview = service.preview(request)
    assert preview.ready_to_materialize, preview.point_blockers
    return request, service


def _entry(store, created, scope, reviewed):
    request, _ = reviewed
    source = _admit(store, created, reviewed)
    packages = install_reviewed_packages(
        store, **scope, expected_head=_position(source)
    )
    population = generate_reviewed_population(
        store, **scope, expected_head=_position(packages)
    )
    tuning, reviews = EntryTuningConfig(), _reviews(request)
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
    entry_args = dict(**scope, expected_head=_position(history))
    with pytest.raises(G2ConflictError, match="requires the completed prestart Entry"):
        preview_reviewed_prestart_draw(store, **entry_args)
    review = preview_reviewed_prestart_entry(store, **entry_args)
    return confirm_reviewed_prestart_entry(
        store, **entry_args, expected_review_fingerprint=review["review_fingerprint"]
    ), history


def _package_at(store, header, scope):
    signed = store.get_json(header["components"][RUN_PACKAGE_COMPONENT_KEY])
    return load_saved_run_package_state(
        {"content": {RUN_PACKAGE_COMPONENT_KEY: signed}}, **scope
    )


def test_seventh_setup_draw_confirms_only_package_and_replays_cold(tmp_path):
    reviewed = _draw_source()
    request, _ = reviewed
    path = tmp_path / "draw.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        entry, history = _entry(store, created, scope, reviewed)
        before = store.authenticated_lineage(**scope)
        parent = before[0][2]
        packages = _package_at(store, parent, scope)
        assert not any(v.package_id == DRAWS for v in packages.package_versions)
        counts = store.revision_count(), _blob_count(store)
        options = dict(**scope, expected_head=_position(entry))
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            preview_reviewed_prestart_draw(
                store, **(options | {"expected_head": _position(history)})
            )
        with pytest.raises(G2IntegrityError, match="another Run"):
            preview_reviewed_prestart_draw(store, **(options | {"run_id": "foreign"}))
        store.db.execute("BEGIN")
        try:
            store.db.execute(
                "INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
                (
                    scope["branch_id"],
                    1,
                    entry["root"],
                    "draft-parent",
                    "draft-link",
                    b"x",
                ),
            )
            with pytest.raises(G2IntegrityError, match="Working Draft tail"):
                preview_reviewed_prestart_draw(store, **options)
        finally:
            store.db.execute("ROLLBACK")
        store.db.execute("BEGIN")
        try:
            store.db.execute(
                "INSERT INTO l5_branches VALUES (?, ?, ?)",
                ("branch-fork-witness", entry["head"], entry["root"]),
            )
            with pytest.raises(G2IntegrityError, match="branch|history"):
                preview_reviewed_prestart_draw(
                    store, **(options | {"branch_id": "branch-fork-witness"})
                )
        finally:
            store.db.execute("ROLLBACK")
        review = preview_reviewed_prestart_draw(store, **options)
        assert review["expected_last_allocated_id"] == len(packages.entities)
        assert (
            review["draw_entities"] == 6
        )  # two Draw rows and four reviewed nominations
        with pytest.raises(G2ConflictError, match="Draw evidence changed"):
            confirm_reviewed_prestart_draw(
                store, **options, expected_review_fingerprint="0" * 64
            )
        assert (store.revision_count(), _blob_count(store)) == counts

        saved = confirm_reviewed_prestart_draw(
            store, **options, expected_review_fingerprint=review["review_fingerprint"]
        )
        assert (
            saved["steps"] == 6 and saved["phase"] == "reviewed_prestart_draw_confirmed"
        )
        new = store.authenticated_lineage(**scope)
        assert new[1:] == before
        head = new[0][2]
        assert head["components"] == {
            **parent["components"],
            RUN_PACKAGE_COMPONENT_KEY: review[RUN_PACKAGE_COMPONENT_KEY],
        }
        assert head["tour_fingerprint"] is head["checkpoint_fingerprint"] is None
        after = _package_at(store, head, scope)
        assert after.entities[: -review["draw_entities"]] == packages.entities
        assert {
            e.source_package_id for e in after.entities[-review["draw_entities"] :]
        } == {DRAWS}
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
    _assert_fresh_without_orm(path, scope, saved, timeout=100)

    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        # A rehashed Seventh header cannot substitute the pre-Draw Package.
        head["components"][RUN_PACKAGE_COMPONENT_KEY] = parent["components"][
            RUN_PACKAGE_COMPONENT_KEY
        ]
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
        with pytest.raises(G2IntegrityError, match="prestart Draw differs from replay"):
            audit_setup(store, **scope)
