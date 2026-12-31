"""Deterministic tests for native Gen II FAX v0.3 v8 portfolio & Finals bridge."""
from __future__ import annotations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_configured_qmain_topology,
)
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import (
    FAX_V03_PORTFOLIO_KIND,
    ReviewedFaxV03PortfolioEdition,
)
from beta_engine.experiment_gen2.native_fax_v03_season import (
    CATEGORY_CODE_TO_WORLD_TOUR,
    build_fax_v03_ordinary_portfolio_document,
    load_fax_v03_design,
)


def test_fax_v03_v8_portfolio_compiles_all_75_ordinary_editions():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = build_fax_v03_ordinary_portfolio_document(design, clock, target_season_index=1)

    assert len(doc.entities) == 75
    assert all(e.entity_kind == FAX_V03_PORTFOLIO_KIND and e.entity_schema_version == 8 for e in doc.entities)

    portfolio = _read_edition_document(doc.entities, clock, doc.explicit_scope)
    assert len(portfolio.editions) == 75
    assert all(isinstance(e, ReviewedFaxV03PortfolioEdition) for e in portfolio.editions)

    by_id = {e.edition_id: e for e in portfolio.editions}
    total_matches = 0
    for row in design["editions"]:
        eid = f"FAX-V03-{row['id']}"
        spec = by_id[eid]
        event = spec.source_event()
        assert event.category == CATEGORY_CODE_TO_WORLD_TOUR[row["category_code"]]
        topology = build_configured_qmain_topology(event)
        assert topology.main.direct_main_slots == row["main_direct_slots"]
        assert topology.main.wild_card_slots == row["main_wild_cards"]
        assert topology.main.unplaced_byes == row["main_byes"]
        assert event.seeds_count == row["main_seeds"]
        assert event.points_table_complete
        total_matches += topology.actual_match_count_if_fully_played

    # 3,416 Main/Finals - 15 Finals + 1,842 Q = 5,243 ordinary matches
    assert total_matches == 5243


def test_fax_v03_v8_portfolio_rejects_wrong_calendar_or_tampered_design():
    design = load_fax_v03_design()
    w52_clock = RunCalendar(weeks_per_year=52, season_start_year_week=1, start_year=2030, season_count=2)
    with pytest.raises(ValueError, match="W=61"):
        build_fax_v03_ordinary_portfolio_document(design, w52_clock, target_season_index=1)

    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    with pytest.raises(ValueError, match="target_season_index"):
        build_fax_v03_ordinary_portfolio_document(design, clock, target_season_index=0)

    tampered = {**design, "status": "tampered"}
    with pytest.raises(ValueError, match="fingerprint"):
        build_fax_v03_ordinary_portfolio_document(tampered, clock, target_season_index=1)


def test_slot_worker_count_env_parsing(monkeypatch):
    from beta_engine.domain.tournaments.calendar_global_slots import _slot_worker_count

    monkeypatch.delenv("SQUASH_GEN2_SLOT_WORKERS", raising=False)
    assert _slot_worker_count() == 1
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "invalid")
    assert _slot_worker_count() == 1
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "0")
    assert _slot_worker_count() == 1
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "4")
    assert _slot_worker_count() in (1, 4)


def test_k27_close_events_never_splits_overlapping_cross_week_edition():
    """K-27 must never close W8 slots of completed P01 (W8-W9) while G03 (W9-W10) keeps W9 open."""
    from types import SimpleNamespace
    from unittest.mock import patch

    from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
        CalendarNativeSportingWeek,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    def _wk(ordinal: int):
        return SimpleNamespace(ordinal=ordinal)

    def _trans(target_ordinal: int):
        obj = object.__new__(CalendarNativeSportingWeek)
        object.__setattr__(obj, "__dict__", {"advance": SimpleNamespace(
            target_week=_wk(target_ordinal), branch_id="branch", weekly_rng=None)})
        return obj

    def _slot(ordinal: int, edition_ids: tuple[str, ...]):
        obj = object.__new__(GlobalSlot)
        first = {"FAX-V03-D01": 67, "FAX-V03-P01": 68, "FAX-V03-G03": 69}
        auths = tuple(SimpleNamespace(
            edition=SimpleNamespace(edition_id=eid),
            canonical_binding=SimpleNamespace(schedule=SimpleNamespace(
                qualification=(SimpleNamespace(week=_wk(first[eid])),))),
        ) for eid in edition_ids)
        object.__setattr__(obj, "__dict__", {"week": _wk(ordinal), "authorities": auths, "accepted": (),
                                             "run_id": "run", "branch_id": "branch"})
        return obj

    # Events from W7 (D01), W8 (P01), W9 (P01 + G03).
    # At W10 transition: D01 and P01 are already closed from state.editions; G03 (W9-W10) is open.
    events = (
        _trans(67), _slot(67, ("FAX-V03-D01",)),
        _trans(68), _slot(68, ("FAX-V03-P01",)),
        _trans(69), _slot(69, ("FAX-V03-P01", "FAX-V03-G03")),
    )
    g03_auth = SimpleNamespace(
        edition=SimpleNamespace(edition_id="FAX-V03-G03", week=_wk(70)),
        canonical_binding=SimpleNamespace(
            schema_version="configured_native_cross_week_binding.v1",
            schedule=SimpleNamespace(qualification=(SimpleNamespace(week=_wk(69)),)),
        ),
    )

    closed_slices: list[tuple] = []

    class _DummyCp:
        def __init__(self, evs):
            self.events = evs

        def model_copy(self, *, update):
            return _DummyCp(update["events"])

    rt = object.__new__(L5Runtime)
    rt.cp = _DummyCp(events)
    rt.state = SimpleNamespace(editions=(g03_auth,))
    rt.cp_hash = SimpleNamespace(close=lambda evs, start: None)
    rt.summary = {}
    rt._close = lambda name, items, keys: closed_slices.append((name, items))

    record: dict = {}
    with patch("beta_engine.domain.tournaments.native_cross_week.is_cross_week", return_value=True):
        L5Runtime._close_events(rt, 70, record)

    # Must close only W7 (2 items: _trans(67), _slot(67)), keeping W8 + W9 intact so P01 is never split.
    assert record["events"] == 2
    assert len(closed_slices) == 1
    assert len(rt.cp.events) == 4
    assert rt.cp.events[0].advance.target_week.ordinal == 68

