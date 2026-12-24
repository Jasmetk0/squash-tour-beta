"""Exact release fixture scope plus explicit no-adoption Stage7 fences."""

from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.application import fax_opening_draw
from beta_engine.application.fax_opening_history import FOLLOWING, HISTORY
from beta_engine.application.pre_alpha_fax_reference_opening import with_opening_plan
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.experiment_gen2 import fax_neutral_setup as setup
from beta_engine.experiment_gen2.fax_setup_four_draw import review_four_draw_document
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.experiment_gen2.test_fax_neutral_setup import _owner, _position
from tests.experiment_gen2.test_fax_neutral_setup import reviewed as reviewed_fixture

_CLOCK = RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")


@pytest.mark.parametrize(("edition", "ordinal"), [("003", 1), ("004", 2)])
def test_stock_following_outputs_no_assigned_draw(monkeypatch, edition, ordinal):
    eid = f"FAX-ACCEPT-WT-{edition}"
    play = entry_position(_CLOCK, ordinal)
    draw_week = entry_position(_CLOCK, ordinal - 1)
    authority = SimpleNamespace(
        event_id=eid, binding=SimpleNamespace(timing=SimpleNamespace(draw=draw_week))
    )
    field, wc = Mock(), Mock()
    field.model_dump.return_value = {"stock_field": "example"}
    wc.model_dump.return_value = {"stock_wc": "example"}
    solver = Mock(
        side_effect=AssertionError("A following field must not assign a draw")
    )
    monkeypatch.setattr(fax_opening_draw, "draw_from_field", solver)
    used = set()
    value = fax_opening_draw._draw_record(authority, field, wc, 123, play, used)
    assert value == {
        "schema_version": "fax_following_field.v1",
        "record_id": f"field-{eid}",
        "event_id": eid,
        "draw_week": draw_week.model_dump(mode="json"),
        "field": field.model_dump.return_value,
        "wild_cards": wc.model_dump.return_value,
        "seed": 123,
    }
    solver.assert_not_called()
    assert not used


@pytest.fixture
def four_packages(tmp_path):
    request, source = reviewed_fixture.__wrapped__()
    world = source.world_adapter.build_document.return_value
    calendar = with_opening_plan(
        world, _source(tmp_path).build_document(request.season), request.opening_plan
    )
    history = fax_opening_draw.document(
        HISTORY,
        [{"record_id": "test-history-marker", "schema_version": "test.fixture.v1"}],
        {"following": FOLLOWING},
    )
    return snapshot_new_run_packages((world, calendar, history), "run", "branch")


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("foreign", "foreign source scope"),
        ("assigned", "assigned/unassigned scope"),
        ("wrong-week", "assigned/unassigned scope"),
        ("missing", "incomplete Edition"),
    ],
)
def test_four_output_refuses_foreign_early_or_incomplete_rows(
    four_packages, case, message
):
    eid = "FAX-ACCEPT-WT-003" if case != "foreign" else "FAX-ACCEPT-WT-005"
    record = {
        "schema_version": "fax_following_field.v1",
        "record_id": f"field-{eid}",
        "event_id": eid,
        "draw_week": entry_position(_CLOCK, 0).model_dump(mode="json"),
        "field": {},
        "wild_cards": {},
        "seed": 123,
    }
    if case == "assigned":
        record["draw"] = {}
    if case == "wrong-week":
        record["draw_week"] = entry_position(_CLOCK, 1).model_dump(mode="json")
    document = fax_opening_draw.document(
        fax_opening_draw.DRAWS, [] if case == "missing" else [record], {}
    )
    with pytest.raises(G2IntegrityError, match=message):
        review_four_draw_document(
            SimpleNamespace(packages=four_packages, document=document), _CLOCK
        )


def test_four_draw_before_stage6_is_sqlite_noop(tmp_path):
    path = tmp_path / "neutral.sqlite"
    created = setup.create_neutral_setup(
        path, display_name="No early four-Edition Draw"
    )
    scope = _owner(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        options = dict(**scope, expected_head=_position(created))
        changes = store.db.total_changes
        with pytest.raises(G2ConflictError, match="completed prestart Entry"):
            setup.preview_reviewed_four_edition_prestart_draw(store, **options)
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            setup.confirm_reviewed_four_edition_prestart_draw(
                store,
                **{**options, "expected_head": ("older-root", "c" * 64)},
                expected_review_fingerprint="e" * 64,
            )
        assert store.db.total_changes == changes


@pytest.mark.parametrize(
    ("preview", "phase", "steps", "message"),
    [
        (
            setup.preview_reviewed_four_edition_prestart_draw,
            "reviewed_prestart_entry_confirmed",
            5,
            "exact Entry mode",
        ),
        (
            setup.preview_fresh_opening_health,
            "reviewed_four_edition_prestart_draw_confirmed",
            6,
            "ends at reviewed prestart Draw",
        ),
    ],
)
def test_draw_modes_cannot_cross_or_reach_health(
    monkeypatch, preview, phase, steps, message
):
    monkeypatch.setattr(
        setup, "audit_setup", lambda *_a, **_kw: {"phase": phase, "steps": steps}
    )
    with pytest.raises(G2ConflictError, match=message):
        preview(
            None, run_id="run", branch_id="branch", expected_head=("head", "0" * 64)
        )
