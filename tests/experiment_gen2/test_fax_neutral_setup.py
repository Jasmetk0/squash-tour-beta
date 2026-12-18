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
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.experiment_gen2.fax_neutral_setup import (
    admit_reviewed_sources,
    audit_setup,
    create_neutral_setup,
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

path, run_id, branch_id, expected_root = sys.argv[1:]
stat = os.stat(path)
with closing(L5Store.inspection_reader(str(Path(path).resolve()), run_id,
                                        (stat.st_dev, stat.st_ino))) as store:
    report = replay_audit(store, run_id, branch_id)
assert report['root'] == expected_root and report['steps'] == 1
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
        ],
        check=True,
        timeout=15,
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
