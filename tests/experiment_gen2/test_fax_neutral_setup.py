"""Small, actual SQLite tests for metadata-only native FAX setup."""

import json
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

import pytest

from beta_engine.application.pre_alpha_fax_reference_source import (
    PreAlphaFaxReferenceRequest,
    PreAlphaFaxReferenceSourcePreviewService,
)
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
    SourceReference,
)
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.experiment_gen2.fax_neutral_setup import (
    admit_reviewed_sources,
    audit_setup,
    create_neutral_setup,
    install_reviewed_packages,
)
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_SCHEMA,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

_APPROVED_PLAN = Path(__file__).parents[1] / "support/fax_reference_opening_v1.json"


@pytest.fixture
def reviewed():
    world = CanonicalPackageDocument(
        package_type=PackageType.WORLD,
        package_id="official_fax_world",
        source_version=1,
        provenance={"source": "synthetic gate fixture"},
        explicit_scope=("world",),
        entities=(
            PackageEntity(
                source_entity_id="CZ",
                entity_kind="world.country.v1",
                entity_schema_version=1,
                scope="world",
                payload={"code": "CZ"},
            ),
        ),
    )
    events = []
    for i in range(1, 81):
        event = SeasonCalendarEvent(
            event_id=f"FAX-ACCEPT-WT-{i:03d}",
            season="2000/2001",
            season_week=1 if i <= 2 else 2,
            calendar_year=2000,
            year_week=37 if i <= 2 else 38,
            template_id="setup-test",
            event_name=f"Edition {i}",
            category={1: "GOLD", 2: "PLATINUM"}.get(i, "REFERENCE"),
            tour_level="WORLD_TOUR",
            host_country="CZE",
            region="EUROPE",
            main_draw_size={1: 24, 2: 32}.get(i, 8),
            qualification_draw_size={1: 16, 2: 24}.get(i, 0),
            qualifier_spots=4 if i <= 2 else 0,
            seeds_count=2,
            wild_cards=0,
            byes=0,
            ranking_status="ranked" if i <= 2 else "unranked",
            ranking_configuration_legacy=False,
        )
        if event.missing_required_point_stages:
            event = event.model_copy(
                update={
                    "ranking_points_table": dict.fromkeys(
                        event.missing_required_point_stages, 17
                    )
                }
            )
        events.append(
            PackageEntity(
                source_entity_id=event.event_id,
                entity_kind="calendar.event.v1",
                entity_schema_version=1,
                scope="season_calendar",
                payload=event.model_dump(mode="json"),
            )
        )
    calendar = CanonicalPackageDocument(
        package_type=PackageType.CALENDAR,
        package_id="calendar-2000-2001",
        source_version=1,
        provenance={"non_canonical_release_fixture": True},
        explicit_scope=("season_calendar",),
        entities=tuple(events),
    )
    req = PreAlphaFaxReferenceRequest(
        display_name="Test FAX",
        world_package_id=world.package_id,
        opening_mode="native_v87.v1",
        opening_plan=json.loads(_APPROVED_PLAN.read_text()),
    )
    source = PreAlphaFaxReferenceSourcePreviewService(
        Mock(build_document=Mock(return_value=world)),
        Mock(build_document=Mock(return_value=calendar)),
    )
    return req, source


def _owner(created):
    return {key: created[key] for key in ("run_id", "branch_id")}


def _position(result):
    return result["head"], result["root"]


def test_neutral_setup_and_exact_sources_round_trip(tmp_path, reviewed, monkeypatch):
    request, source = reviewed
    path = tmp_path / "neutral.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    preview = source.preview(request)
    assert preview.ready_to_materialize
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        origin = store.read_header(scope["run_id"], *_position(created))
        assert origin["components"] == {} and origin["steps"] == []
        assert origin["checkpoint_fingerprint"] is origin["tour_fingerprint"] is None
        assert origin["parent_revision_id"] is origin["parent_root"] is None
        assert origin["payload_schema_version"] == FAX_SETUP_SCHEMA
        assert replay_audit(store, **scope) == {
            k: v for k, v in created.items() if k not in scope
        }
        admitted = admit_reviewed_sources(
            store,
            **scope,
            expected_head=_position(created),
            request=request,
            source_service=source,
            expected_preview_fingerprint=preview.preview_fingerprint,
        )
        assert admitted["phase"] == "reviewed_sources_only"
        assert admitted["steps"] == 1
        new = store.read_header(scope["run_id"], *_position(admitted))
        assert (new["parent_revision_id"], new["parent_root"]) == _position(created)
        assert new["payload_schema_version"] == FAX_SETUP_SCHEMA
        assert set(new["components"]) == {"world_document", "calendar_document"}
        assert new["checkpoint_fingerprint"] is new["tour_fingerprint"] is None
        assert store.read_header(scope["run_id"], *_position(created)) == origin
        assert (
            source.world_adapter.build_document.call_count == 2
        )  # Preview and one admission
        assert source.calendar_adapter.build_document.call_count == 2
        with pytest.raises(G2ConflictError, match="already"):
            admit_reviewed_sources(
                store,
                **scope,
                expected_head=_position(admitted),
                request=request,
                source_service=source,
                expected_preview_fingerprint=preview.preview_fingerprint,
            )
    with (
        closing(L5Store(path, run_id=scope["run_id"])) as store,
        closing(store.fresh_reader()) as reader,
    ):
        from beta_engine.domain.calendar.run_calendar import RunCalendar

        def changed_default(_cls):
            raise AssertionError(
                "A future global FAX default must not participate in replay"
            )

        with monkeypatch.context() as defaults:
            defaults.setattr(RunCalendar, "fax_default", classmethod(changed_default))
            assert replay_audit(reader, **scope) == admitted
        with pytest.raises(ValueError, match="anchor-free"):
            replay_audit(reader, **scope, from_anchor=True)
        from beta_engine.experiment_gen2 import runtime_l2
        from beta_engine.experiment_gen2.runtime_l5 import G2Unsupported, L5Runtime

        monkeypatch.setattr(runtime_l2, "INCR", True)
        monkeypatch.setattr(runtime_l2, "CHECK", False)
        runtime = L5Runtime(reader, scope["run_id"], scope["branch_id"])
        with pytest.raises(G2Unsupported, match="no verified sporting activation"):
            runtime._load_head(semantic=False)

    _assert_fresh_without_orm(path, scope, admitted)


def _assert_fresh_without_orm(path, scope, admitted, *, timeout=15):
    # Real fresh-process, read-only replay cannot quietly hydrate stock ORM
    # or the sporting runtime to pass this setup-only proof.
    script = """
import os
import sys
from pathlib import Path
from contextlib import closing

class RejectStock:
    def find_spec(self, name, *_):
        if name.startswith(('sqlalchemy', 'beta_engine.infrastructure.db',
                            'beta_engine.experiment_gen2.runtime_l5')):
            raise AssertionError(name)

sys.meta_path.insert(0, RejectStock())
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.l5store import L5Store

path, run_id, branch_id, expected_root, steps = sys.argv[1:]
stat = os.stat(path)
with closing(L5Store.inspection_reader(str(Path(path).resolve()), run_id,
                                        (stat.st_dev, stat.st_ino))) as store:
    report = replay_audit(store, run_id, branch_id)
assert report['root'] == expected_root and report['steps'] == int(steps)
"""
    subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(path),
            scope["run_id"],
            scope["branch_id"],
            admitted["root"],
            str(admitted["steps"]),
        ],
        check=True,
        timeout=timeout,
    )


def test_wrong_owner_stale_and_changed_sources_are_noops(tmp_path, reviewed):
    request, source = reviewed
    path = tmp_path / "neutral.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    preview = source.preview(request)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:

        def count_blobs():
            return store.db.execute("SELECT count(*) FROM l5_blobs").fetchone()[0]

        before = store.revision_count(), count_blobs()
        common = dict(
            request=request,
            source_service=source,
            expected_preview_fingerprint=preview.preview_fingerprint,
            **scope,
            expected_head=_position(created),
        )
        with pytest.raises(ValueError, match="pinned"):
            admit_reviewed_sources(store, **{**common, "expected_head": None})
        with pytest.raises(G2IntegrityError, match="another Run"):
            admit_reviewed_sources(store, **{**common, "run_id": "wrong"})
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            admit_reviewed_sources(
                store, **{**common, "expected_head": (created["head"], "stale")}
            )
        with pytest.raises(ValueError, match="another neutral Run"):
            admit_reviewed_sources(
                store,
                **{
                    **common,
                    "request": request.model_copy(update={"display_name": "Wrong"}),
                },
            )
        changed = source.world_adapter.build_document.return_value
        source.world_adapter.build_document.return_value = changed.model_copy(
            update={"provenance": {"source": "different"}}
        )
        with pytest.raises(G2ConflictError, match="Preview changed"):
            admit_reviewed_sources(store, **common)
        assert (store.revision_count(), count_blobs()) == before
        assert _position(audit_setup(store, **scope)) == _position(created)


def test_integrity_replay_rejects_unexpected_sporting_state(tmp_path, reviewed):
    request, source = reviewed
    path = tmp_path / "neutral.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        admitted = admit_reviewed_sources(
            store,
            **scope,
            expected_head=_position(created),
            request=request,
            source_service=source,
            expected_preview_fingerprint=source.preview(request).preview_fingerprint,
        )
        header = store.read_header(scope["run_id"], *_position(admitted))
        # Deliberately malformed Saved test fixture. It has a correct content
        # root, so a replay that checks only header hashes would accept it.
        header["tour_fingerprint"] = "f" * 64
        from beta_engine.experiment_gen2.l5store import digest_text

        raw = u_text(header)
        root = digest_text(raw)
        store.db.execute(
            "UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?",
            (root, raw, admitted["head"]),
        )
        store.db.execute(
            "UPDATE l5_branches SET head_root=? WHERE branch_id=?",
            (root, scope["branch_id"]),
        )
        with pytest.raises(G2IntegrityError, match="differs from replay"):
            replay_audit(store, **scope)


def test_head_change_during_review_cannot_publish_second_child(tmp_path, reviewed):
    request, source = reviewed
    path = tmp_path / "neutral.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    preview = source.preview(request)
    world = source.world_adapter.build_document.return_value
    competitor = PreAlphaFaxReferenceSourcePreviewService(
        Mock(build_document=Mock(return_value=world)),
        source.calendar_adapter,
    )
    common = dict(
        request=request,
        **scope,
        expected_head=_position(created),
        expected_preview_fingerprint=preview.preview_fingerprint,
    )
    winner = []

    def competing_save(_):
        with closing(L5Store(path, run_id=scope["run_id"])) as other:
            winner.append(
                admit_reviewed_sources(other, source_service=competitor, **common)
            )
        return world

    source.world_adapter.build_document.side_effect = competing_save
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            admit_reviewed_sources(store, source_service=source, **common)
        assert store.revision_count() == 2 and winner == [audit_setup(store, **scope)]


def _admit(store, created, reviewed):
    request, source = reviewed
    return admit_reviewed_sources(
        store,
        **_owner(created),
        expected_head=_position(created),
        request=request,
        source_service=source,
        expected_preview_fingerprint=source.preview(request).preview_fingerprint,
    )


def test_reviewed_package_install_keeps_both_v1_ancestors_and_is_cold_replayable(
    tmp_path, reviewed
):
    path = tmp_path / "packages.sqlite"
    created = create_neutral_setup(path, display_name=reviewed[0].display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        second = _admit(store, created, reviewed)
        # Exact outputs captured from the pre-install parent on this fixture.
        assert _position(created) == (
            "saved-revision-af1cf05983b021ec9eedbac4f8c40975",
            "413ce8200dd6cbdeac55d29339bb1218cf145fd9efe40296281a3a14e91bf737",
        )
        assert _position(second) == (
            "saved-revision-b056ab7729d31416fe9b0682c3d29078",
            "a23dfe0030b2c8e1aba4e9071f093653e76f6a3edd19a6a4705f785deaab0200",
        )
        saved = install_reviewed_packages(
            store, **scope, expected_head=_position(second)
        )
        assert saved["steps"] == 2 and saved["phase"] == "reviewed_packages_installed"
        headers = store.authenticated_lineage(**scope)
        assert tuple(row[:2] for row in headers) == (
            _position(saved),
            _position(second),
            _position(created),
        )
        current, source, origin = (row[2] for row in headers)
        assert origin["components"] == {}
        assert set(current["components"]) == {
            RUN_PACKAGE_COMPONENT_KEY,
            *source["components"],
        }
        assert current["tour_fingerprint"] is current["checkpoint_fingerprint"] is None
        component = store.get_json(current["components"][RUN_PACKAGE_COMPONENT_KEY])
        state = load_saved_run_package_state(
            {"content": {RUN_PACKAGE_COMPONENT_KEY: component}},
            **scope,
        )
        assert [p.package_id for p in state.package_versions] == [
            "calendar-2000-2001",
            "official_fax_world",
        ]
        assert [e.run_local_id for e in state.entities] == list(range(1, 82))
        assert [e.source_entity_id for e in state.entities] == [
            "CZ",
            *(f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 81)),
        ]
        assert all(
            e.provenance == "package"
            and not e.references
            and e.content_fingerprint == e.source_baseline_fingerprint
            for e in state.entities
        )
        assert list(store.db.execute("PRAGMA quick_check")) == [("ok",)]
    _assert_fresh_without_orm(path, scope, saved)


def test_wrong_stage_stale_foreign_and_rolled_back_install_leave_no_writes(
    tmp_path, reviewed, monkeypatch
):
    path = tmp_path / "packages.sqlite"
    created = create_neutral_setup(path, display_name=reviewed[0].display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:

        def counts():
            return store.revision_count(), store.db.execute(
                "SELECT COUNT(*) FROM l5_blobs"
            ).fetchone()[0]

        before = counts()
        with pytest.raises(G2ConflictError, match="requires the Reviewed Sources"):
            install_reviewed_packages(store, **scope, expected_head=_position(created))
        assert counts() == before

        source = _admit(store, created, reviewed)
        before = counts()
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            install_reviewed_packages(store, **scope, expected_head=_position(created))
        with pytest.raises(G2IntegrityError, match="another Run"):
            install_reviewed_packages(
                store,
                run_id="other",
                branch_id=scope["branch_id"],
                expected_head=_position(source),
            )

        def fail_pointer(*args, **kwargs):
            raise G2ConflictError(
                "Injected publication failure after inserting revision"
            )

        monkeypatch.setattr(store, "move_branch", fail_pointer)
        with pytest.raises(G2ConflictError, match="Injected publication failure"):
            install_reviewed_packages(store, **scope, expected_head=_position(source))
        assert counts() == before
        assert audit_setup(store, **scope) == source


def test_referenced_input_can_be_reviewed_but_not_installed_without_resolver(
    tmp_path, reviewed
):
    request, adapter = reviewed
    calendar = adapter.calendar_adapter.build_document.return_value
    first, *rest = calendar.entities
    foreign = SourceReference(
        source_package_id="other",
        source_entity_id="external",
        expected_entity_kind="calendar.event.v1",
    )
    adapter.calendar_adapter.build_document.return_value = calendar.model_copy(
        update={
            "entities": (first.model_copy(update={"references": (foreign,)}), *rest)
        }
    )
    path = tmp_path / "packages.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        source = _admit(store, created, reviewed)
        before = store.db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
        with pytest.raises(ValueError, match="complete self-contained"):
            install_reviewed_packages(store, **scope, expected_head=_position(source))
        assert audit_setup(store, **scope) == source
        assert store.db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == before


def test_package_replay_rejects_another_valid_but_unreviewed_snapshot(
    tmp_path, reviewed
):
    path = tmp_path / "packages.sqlite"
    created = create_neutral_setup(path, display_name=reviewed[0].display_name)
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        second = _admit(store, created, reviewed)
        saved = install_reviewed_packages(
            store, **scope, expected_head=_position(second)
        )
        header = store.read_header(scope["run_id"], *_position(saved))
        key = RUN_PACKAGE_COMPONENT_KEY
        original = store.get_json(header["components"][key])
        state = load_saved_run_package_state({"content": {key: original}}, **scope)
        # Reordering versions preserves DTO validity and ownership, but it
        # must not reproduce the exact reviewed stock layout on replay.
        changed = state.model_copy(
            update={"package_versions": tuple(reversed(state.package_versions))}
        )
        component = {
            "fingerprint": changed.fingerprint,
            "state": changed.model_dump(mode="json"),
        }
        assert (
            load_saved_run_package_state({"content": {key: component}}, **scope)
            == changed
        )
        header["components"][key] = store.put_blob(u_text(component))
        from beta_engine.experiment_gen2.l5store import digest_text

        raw = u_text(header)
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
            G2IntegrityError, match="Package installation differs from replay"
        ):
            replay_audit(store, **scope)


def test_activation_preflight_pins_signed_documents_and_never_grants_write(tmp_path, reviewed):
    import hashlib

    from tools.audit_gen2_fax_saved_pilot import _activation_preflight

    request, source = reviewed
    path = tmp_path / "preflight.sqlite"
    created = create_neutral_setup(path, display_name=request.display_name)
    scope = _owner(created)
    preview = source.preview(request)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        admitted = admit_reviewed_sources(
            store, **scope, expected_head=_position(created), request=request,
            source_service=source, expected_preview_fingerprint=preview.preview_fingerprint,
        )
        saved = store.read_header(scope["run_id"], *_position(admitted))
        pins = tuple(saved["components"][name] for name in ("world_document", "calendar_document"))

    before = hashlib.sha256(path.read_bytes()).hexdigest()
    info = path.stat()
    with closing(L5Store.inspection_reader(path, scope["run_id"], (info.st_dev, info.st_ino))) as store:
        store.db.execute("PRAGMA query_only=ON")
        with pytest.raises(ValueError, match="reviewed digests"):
            _activation_preflight(store, **scope, expected_head=_position(admitted), sources=("0" * 64, pins[1]))
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            _activation_preflight(store, **scope, expected_head=_position(created), sources=pins)
        proof = _activation_preflight(store, **scope, expected_head=_position(admitted), sources=pins)
        assert not proof["activation_allowed"] and not proof["sporting_replay_performed"]
        assert proof["source_root"] == admitted["root"]
        assert proof["authenticated_revisions"] == 2
        assert set(proof["blockers"]) == {
            "ordinary-managed-fax-writer-and-restore-not-supported",
            "four-edition-w3-completion-not-present",
        }
        assert store.db.total_changes == 0
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before
