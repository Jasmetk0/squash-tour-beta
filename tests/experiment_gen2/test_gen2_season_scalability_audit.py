"""Deterministic audit reproductions of fixed 50-season limits across Gen II and core layers.

These tests record exact current fail-closed boundaries (without modifying production
contracts or implementing horizon-extension proposal #2469) so future versioned
scalability work has executable, layer-by-layer baselines.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from beta_engine.application.run_calendar_read_authority import (
    require_supported_full_simulation_calendar,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.finals.participant_selection import (
    WorldTourFinalsParticipantSelectionConfiguration,
)
from beta_engine.domain.finals.race_configuration import (
    WorldTourFinalsRaceConfiguration,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.tournaments.configured_qmain import (
    configured_ranked_publication_week,
)
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.format_authority import TournamentFormatAuthority
from beta_engine.domain.tournaments.native_canonical_knockout import (
    validate_ranked_publication_week,
)
from beta_engine.experiment_gen2 import native_finals_admission as finals_admission
from beta_engine.experiment_gen2.native_fax_v03_season import (
    _native_edition_id,
    build_fax_v03_multi_season_portfolio_document,
    load_fax_v03_design,
)
from beta_engine.infrastructure.db.models import (
    Base,
    OfficialRankingCandidateModel,
    SeasonClosingRankingModel,
)


def test_core_domain_schemas_hard_cap_season_index_at_49():
    assert RankingWeek(season_index=49, week=61).ordinal == 3049
    with pytest.raises(ValidationError):
        RankingWeek(season_index=50, week=1)
    for model_cls, field_name in (
        (WorldTourFinalsRaceConfiguration, "target_season_index"),
        (WorldTourFinalsParticipantSelectionConfiguration, "target_season_index"),
        (TournamentEntryField, "finals_target_season_index"),
        (TournamentDrawInputAuthority, "finals_target_season_index"),
        (TournamentFormatAuthority, "target_season_index"),
    ):
        field = model_cls.model_fields[field_name]
        le_values = [meta.le for meta in field.metadata if hasattr(meta, "le")]
        assert le_values == [49], f"{model_cls.__name__}.{field_name} expected le=49, got {le_values}"


def test_fax_v03_multi_season_builder_blocks_50_playable_seasons_with_preseason():
    design = load_fax_v03_design()
    clock_51 = RunCalendar.fax_default(start_year=2000, season_count=51)
    assert clock_51.season_count == 51
    assert _native_edition_id("FAX-V03-WC", 49, qualified=True) == "FAX-V03-S49XWC"
    with pytest.raises(ValueError, match=r"1\.\.49"):
        _native_edition_id("FAX-V03-WC", 50, qualified=True)
    with pytest.raises(ValueError, match=r"1\.\.49"):
        build_fax_v03_multi_season_portfolio_document(
            design, clock_51, first_season_index=1, season_count=50
        )


def test_three_digit_season_index_exceeds_v8_edition_id_pattern_for_long_suffixes():
    design = load_fax_v03_design()
    v8_pattern = re.compile(r"^FAX-V03-[A-Z0-9]{2,16}$")
    longest_raw = max((row["id"] for row in design["editions"]), key=len)
    assert len(longest_raw) <= 12
    # Two-digit season_index fits the 16-char suffix budget even at the max 12-char suffix.
    assert v8_pattern.match("FAX-V03-S49X" + "A" * 12) is not None
    # Three-digit season_index (>= 100) overflows 16 chars when suffix length is 12.
    assert v8_pattern.match("FAX-V03-S100X" + "A" * 12) is None
    # Current FAX v0.3 template IDs fit 3-digit season_index only because max suffix < 12.
    assert v8_pattern.match(f"FAX-V03-S100X{longest_raw}") is not None


def test_knockout_and_finals_admission_reject_season_index_50():
    clock = RunCalendar.fax_default(start_year=2000, season_count=52)
    week_50 = RunWeekPosition(calendar=clock, season_index=50, week=55)
    with pytest.raises(ValueError, match="W52 or W61 ranking clock"):
        configured_ranked_publication_week(week_50)
    with pytest.raises(ValueError, match="61-week ranking clock"):
        validate_ranked_publication_week(week_50, configured=False)

    spec = SimpleNamespace(edition_id="FAX-V03-S50XFIN", cutoff_week=week_50, participant_capacity=8)
    pilot = SimpleNamespace(finals=spec, finals_for=lambda eid: spec if eid == spec.edition_id else None)
    rt = SimpleNamespace(k27_enabled=True)
    with pytest.raises(ValueError, match="shared v1 Race schema bounds"):
        finals_admission._build(
            rt, pilot, command_id="cmd-s50", source_saved_head="a" * 64,
            historical=False, spec=spec, archive=None,
        )


def test_legacy_full_simulation_guard_and_sqlite_checks_reject_51_season_calendar():
    clock_51 = RunCalendar.fax_default(start_year=2000, season_count=51)
    with pytest.raises(ValueError, match="variable weeks, offset, start year or horizon"):
        require_supported_full_simulation_calendar(clock_51)

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(
            SeasonClosingRankingModel(
                run_id="run-s50", branch_id="branch-s50",
                season_index=50, completed_ordinal=3049,
                fingerprint="a" * 64, payload_json="{}",
            )
        )
        with pytest.raises(IntegrityError, match="ck_season_closing_ranking_season"):
            session.flush()
        session.rollback()

        session.add(
            OfficialRankingCandidateModel(
                run_id="run-s50", branch_id="branch-s50",
                week_ordinal=3050, fingerprint="b" * 64, payload_json="{}",
            )
        )
        with pytest.raises(IntegrityError, match="ck_official_candidate_week"):
            session.flush()
