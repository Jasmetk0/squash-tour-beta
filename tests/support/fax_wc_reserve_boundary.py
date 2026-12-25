"""Support fixtures for issue #2454 FAX WC Q192 reserve-boundary checks.

Uses the real FAX v0.3 design/builder, canonical ranking/field resolvers, and
real Gen II SQLite/HTTP harness without modifying production code or rules.
"""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer,
    CalendarRankingResult,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.configured_qmain import (
    GeneralConfiguredQMainGeometry,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryField,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import REVIEWED_Q_WC_KIND
from beta_engine.experiment_gen2.native_fax_v03_season import (
    build_fax_v03_ordinary_portfolio_document,
    load_fax_v03_design,
)
from beta_engine.experiment_gen2.native_qmain import entry_capacity
from tests.api.test_gen2_native_portfolio_general_geometry import general_document


def load_fax_wc_spec(
    *,
    target_season_index: int = 1,
    reserve_depth: int = 32,
    season_qualified_ids: bool = False,
):
    """Build the real FAX v0.3 ordinary portfolio and return its W46 WC spec."""
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(
        start_year=2030,
        season_count=max(2, target_season_index + 1),
    )
    document = build_fax_v03_ordinary_portfolio_document(
        design,
        clock,
        target_season_index=target_season_index,
        reserve_depth=reserve_depth,
        season_qualified_ids=season_qualified_ids,
    )
    pilot = _read_edition_document(document.entities, clock, document.explicit_scope)
    w46_editions = [edition for edition in pilot.editions if edition.draw_week.week == 46]
    assert len(w46_editions) == 1
    return design, clock, pilot, w46_editions[0]


def build_ranked_wc_field(
    spec,
    *,
    adjusted_q_pool_size: int,
    run_id: str = "run-fax-2454",
    branch_id: str = "timeline-1",
    command_id: str = "cmd-draw-fax-wc",
) -> tuple[TournamentRankingSnapshotAuthority, TournamentEntryField, tuple[str, ...]]:
    """Build an authentic frozen Entry Field sized by post-Main-WC Q pool length.

    Total frozen applicants equal:
        direct_main_slots (96) + main_wild_cards (8) + adjusted_q_pool_size.
    Because Main WC promotes positions 97..104 (8 players) out of Q, the
    resulting adjusted Q + below-cut pool has exact length adjusted_q_pool_size.
    """
    capacity = entry_capacity(spec)
    total_players = capacity.direct_main_slots + capacity.wild_card_slots + adjusted_q_pool_size
    clock = spec.week.calendar
    pub_pos = spec.dates()["ranking_publication_week"]
    pub_week = CalendarRankingWeek(season_index=pub_pos.season_index, week=pub_pos.week)
    completed_ord = pub_pos.ordinal - 1
    completed_week = CalendarRankingWeek(
        season_index=completed_ord // clock.weeks_per_year,
        week=(completed_ord % clock.weeks_per_year) + 1,
    )
    entry_week = CalendarRankingWeek(season_index=0, week=1)

    player_ids = tuple(f"fax-p-{i:04d}" for i in range(1, total_players + 1))
    players = tuple(
        CalendarRankingPlayer(
            player_id=pid,
            tie_break_token=f"tb-{i:04d}",
            tour_entry_week=entry_week,
        )
        for i, pid in enumerate(player_ids, start=1)
    )
    results = tuple(
        CalendarRankingResult(
            edition_id="FAX-V03-SEED-POINTS",
            player_id=pid,
            source_fingerprint=canonical_hash(["seed-result", pid]),
            completed_week=completed_week,
            first_publication_week=pub_week,
            main_points=(total_players - i + 1) * 10,
        )
        for i, pid in enumerate(player_ids, start=1)
    )
    snapshot = calculate_calendar_official_ranking(
        run_id=run_id,
        branch_id=branch_id,
        run_calendar=clock,
        week=pub_week,
        policy=OfficialRankingPolicy(policy_id="fax-official-best15.v1", best_n=15),
        players=players,
        results=results,
    )
    ranking = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=run_id,
        branch_id=branch_id,
        event_id=spec.edition_id,
        ranking_week=pub_pos,
        ranking_snapshot=snapshot,
        adopted_by_command_id=command_id,
    )
    applications = tuple(
        TournamentEntryApplication(
            application_id=f"app-{i:04d}",
            run_id=run_id,
            branch_id=branch_id,
            event_id=spec.edition_id,
            player_id=pid,
            entry_window="main",
            decision_slot_ordinal=1,
            nr_tie_break_token=f"nr-{i:04d}",
            eligible=True,
        )
        for i, pid in enumerate(player_ids, start=1)
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking,
        applications=applications,
        capacity=capacity,
    )
    assert tuple(row.player_id for row in snapshot.rows) == player_ids
    return ranking, field, player_ids


def build_analogous_q16_document(
    clock: RunCalendar,
    *,
    q_reserve_order: tuple[int, ...],
    main_reserve_order: tuple[int, ...] = (21, 22),
) -> CanonicalPackageDocument:
    """Smaller analogous Q16 (24/16/4) portfolio package for real SQLite/HTTP tests.

    Distinct from the FAX Q192 WC geometry:
    - Main 24 = 18 direct + 2 Main WC (positions 19..20) + 4 qualifiers
    - Q 16 = 12 direct + 4 Q WC (positions 13..16) + explicit q_reserve_order
    """
    shape = GeneralConfiguredQMainGeometry(
        main_entrants=24,
        qualification_entrants=16,
        qualifier_spots=4,
    )
    raw = general_document(clock, shape, multi_week=True).model_dump(mode="json")
    row, = raw["entities"]
    row.update(entity_kind=REVIEWED_Q_WC_KIND, entity_schema_version=7)
    payload = row["payload"]
    payload["tuning"]["baseline_bias"] = 20
    payload.update(
        schema_version=REVIEWED_Q_WC_KIND,
        availability_policy="concrete-same-venue-slots.v1",
        reviewed_initial_main_wild_cards={
            "schema_version": "reviewed_initial_wc_field_positions.v1",
            "nominees": [19, 20],
            "reserve_order": list(main_reserve_order),
            "explicitly_unavailable": [],
            "operator_label": "Issue 2454 analogous Q16 review",
            "audit_reason": "Two Main WC positions promoted from Q",
        },
        reviewed_initial_qualification_wild_cards={
            "schema_version": "reviewed_initial_wc_field_positions.v1",
            "nominees": [13, 14, 15, 16],
            "reserve_order": list(q_reserve_order),
            "explicitly_unavailable": [],
            "operator_label": "Issue 2454 analogous Q16 review",
            "audit_reason": "Explicit Q WC positions and reserves on frozen field",
        },
    )
    return CanonicalPackageDocument.model_validate(raw)


@dataclass(frozen=True, slots=True)
class SqliteStoreSnapshot:
    branches: tuple[tuple[str, str, str], ...]
    revisions: tuple[tuple[str, str, int, str, str], ...]
    drafts: tuple[tuple[str, int, str, str, str], ...]
    blobs: tuple[tuple[str, str], ...]


def snapshot_sqlite_state(career) -> SqliteStoreSnapshot:
    """Read-only SQLite snapshot of L5 branch heads, revisions, drafts, and blob digests/contents."""
    import hashlib

    with closing(career.sqlite()) as db:
        branches = tuple(
            db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
        )
        revisions = tuple(
            (revision_id, branch_id, sequence, root, hashlib.sha256(header).hexdigest())
            for revision_id, branch_id, sequence, root, header in db.execute(
                "SELECT revision_id, branch_id, sequence, root, header FROM l5_revisions "
                "ORDER BY branch_id, sequence"
            ).fetchall()
        )
        drafts = tuple(
            (branch_id, seq, base_root, link, hashlib.sha256(body).hexdigest())
            for branch_id, seq, base_root, link, body in db.execute(
                "SELECT branch_id, seq, base_root, link, body FROM l5_drafts ORDER BY branch_id, seq"
            ).fetchall()
        )
        blobs = tuple(
            (digest, hashlib.sha256(body).hexdigest())
            for digest, body in db.execute(
                "SELECT digest, body FROM l5_blobs ORDER BY digest"
            ).fetchall()
        )
    return SqliteStoreSnapshot(
        branches=branches,
        revisions=revisions,
        drafts=drafts,
        blobs=blobs,
    )
