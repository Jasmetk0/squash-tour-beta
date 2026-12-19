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
