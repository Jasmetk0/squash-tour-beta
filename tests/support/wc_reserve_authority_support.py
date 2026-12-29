"""Focused, reusable fixtures for Gen II WC reserve authority v1/v2 verification."""

from __future__ import annotations

import hashlib
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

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
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_portfolio_general_geometry import general_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


def load_fax_wc_spec(
    *,
    target_season_index: int = 1,
    reserve_depth: int = 32,
    season_qualified_ids: bool = False,
    wc_field_position_version: str = "v1",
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
        wc_field_position_version=wc_field_position_version,
    )
    pilot = _read_edition_document(document.entities, clock, document.explicit_scope)
    w46_editions = [edition for edition in pilot.editions if edition.draw_week.week == 46]
    assert len(w46_editions) == 1
    return design, clock, pilot, w46_editions[0]


@dataclass(frozen=True, slots=True)
class FieldOwnerContext:
    run_id: str = "run-fax-wc-v2"
    branch_id: str = "timeline-1"
    command_id: str = "cmd-draw-fax-wc"


def _build_ranking_authority(
    spec,
    player_ids: tuple[str, ...],
    owner: FieldOwnerContext,
) -> TournamentRankingSnapshotAuthority:
    clock = spec.week.calendar
    pub_pos = spec.dates()["ranking_publication_week"]
    pub_week = CalendarRankingWeek(season_index=pub_pos.season_index, week=pub_pos.week)
    completed_ord = pub_pos.ordinal - 1
    completed_week = CalendarRankingWeek(
        season_index=completed_ord // clock.weeks_per_year,
        week=(completed_ord % clock.weeks_per_year) + 1,
    )
    entry_week = CalendarRankingWeek(season_index=0, week=1)
    total = len(player_ids)
    players = tuple(
        CalendarRankingPlayer(player_id=pid, tie_break_token=f"tb-{i:04d}", tour_entry_week=entry_week)
        for i, pid in enumerate(player_ids, start=1)
    )
    results = tuple(
        CalendarRankingResult(
            edition_id="FAX-V03-SEED-POINTS",
            player_id=pid,
            source_fingerprint=canonical_hash(["seed-result", pid]),
            completed_week=completed_week,
            first_publication_week=pub_week,
            main_points=(total - i + 1) * 10,
        )
        for i, pid in enumerate(player_ids, start=1)
    )
    snapshot = calculate_calendar_official_ranking(
        run_id=owner.run_id,
        branch_id=owner.branch_id,
        run_calendar=clock,
        week=pub_week,
        policy=OfficialRankingPolicy(policy_id="fax-official-best15.v1", best_n=15),
        players=players,
        results=results,
    )
    assert tuple(row.player_id for row in snapshot.rows) == player_ids
    return TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=owner.run_id,
        branch_id=owner.branch_id,
        event_id=spec.edition_id,
        ranking_week=pub_pos,
        ranking_snapshot=snapshot,
        adopted_by_command_id=owner.command_id,
    )


def _build_applications(
    spec,
    player_ids: tuple[str, ...],
    owner: FieldOwnerContext,
) -> tuple[TournamentEntryApplication, ...]:
    return tuple(
        TournamentEntryApplication(
            application_id=f"app-{i:04d}",
            run_id=owner.run_id,
            branch_id=owner.branch_id,
            event_id=spec.edition_id,
            player_id=pid,
            entry_window="main",
            decision_slot_ordinal=1,
            nr_tie_break_token=f"nr-{i:04d}",
            eligible=True,
        )
        for i, pid in enumerate(player_ids, start=1)
    )


def build_ranked_field_for_total(
    spec,
    *,
    total_players: int,
    owner: FieldOwnerContext = FieldOwnerContext(),
) -> tuple[TournamentRankingSnapshotAuthority, TournamentEntryField, tuple[str, ...]]:
    """Build an authentic frozen Entry Field for an exact total applicant count."""
    capacity = entry_capacity(spec)
    player_ids = tuple(f"fax-p-{i:04d}" for i in range(1, total_players + 1))
    ranking = _build_ranking_authority(spec, player_ids, owner)
    apps = _build_applications(spec, player_ids, owner)
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking, applications=apps, capacity=capacity,
    )
    return ranking, field, player_ids


def build_ranked_wc_field(
    spec,
    *,
    adjusted_q_pool_size: int,
    owner: FieldOwnerContext = FieldOwnerContext(),
) -> tuple[TournamentRankingSnapshotAuthority, TournamentEntryField, tuple[str, ...]]:
    """Build a frozen Entry Field sized by exact post-Main-WC adjusted Q pool length."""
    capacity = entry_capacity(spec)
    total = capacity.direct_main_slots + capacity.wild_card_slots + adjusted_q_pool_size
    return build_ranked_field_for_total(spec, total_players=total, owner=owner)


@dataclass(frozen=True, slots=True)
class WcPayloadSpec:
    nominees: tuple[int, ...]
    reserves: tuple[int, ...]
    version: str = "v1"
    max_reserve_count: int | None = None
    unavailable: tuple[int, ...] = ()
    label: str = "WC reserve authority review"
    reason: str = "Explicit ordinal positions on frozen field"


def wc_position_payload(cfg: WcPayloadSpec) -> dict[str, Any]:
    """Construct a canonical v1 or v2 ordinal WC review payload."""
    payload: dict[str, Any] = {
        "schema_version": f"reviewed_initial_wc_field_positions.{cfg.version}",
        "nominees": list(cfg.nominees),
        "reserve_order": list(cfg.reserves),
        "explicitly_unavailable": list(cfg.unavailable),
        "operator_label": cfg.label,
        "audit_reason": cfg.reason,
    }
    if cfg.version == "v2":
        payload["max_reserve_count"] = (
            len(cfg.reserves) if cfg.max_reserve_count is None else cfg.max_reserve_count
        )
    return payload


@dataclass(frozen=True, slots=True)
class Q16DocumentOptions:
    q_reserve_order: tuple[int, ...]
    main_reserve_order: tuple[int, ...] = (21, 22)
    version: str = "v1"
    max_q_reserves: int | None = None
    max_main_reserves: int | None = None
    q_nominees: tuple[int, ...] = (13, 14, 15, 16)
    q_unavailable: tuple[int, ...] = ()


def build_analogous_q16_document(
    clock: RunCalendar,
    options: Q16DocumentOptions,
) -> CanonicalPackageDocument:
    """Smaller analogous Q16 (24/16/4) portfolio package for real SQLite/HTTP E2E tests."""
    shape = GeneralConfiguredQMainGeometry(
        main_entrants=24, qualification_entrants=16, qualifier_spots=4,
    )
    raw = general_document(clock, shape, multi_week=True).model_dump(mode="json")
    row, = raw["entities"]
    row.update(entity_kind=REVIEWED_Q_WC_KIND, entity_schema_version=7)
    payload = row["payload"]
    payload["tuning"]["baseline_bias"] = 20
    payload.update(
        schema_version=REVIEWED_Q_WC_KIND,
        availability_policy="concrete-same-venue-slots.v1",
        reviewed_initial_main_wild_cards=wc_position_payload(
            WcPayloadSpec(
                nominees=(19, 20),
                reserves=options.main_reserve_order,
                version=options.version,
                max_reserve_count=options.max_main_reserves,
                label="Analogous Q16 Main WC review",
                reason="Two Main WC positions promoted from Q",
            )
        ),
        reviewed_initial_qualification_wild_cards=wc_position_payload(
            WcPayloadSpec(
                nominees=options.q_nominees,
                reserves=options.q_reserve_order,
                version=options.version,
                max_reserve_count=options.max_q_reserves,
                unavailable=options.q_unavailable,
                label="Analogous Q16 Q WC review",
                reason="Explicit Q WC positions and reserves",
            )
        ),
    )
    return CanonicalPackageDocument.model_validate(raw)


def build_concurrent_q16_pair_document(
    clock: RunCalendar,
    options: Q16DocumentOptions,
) -> CanonicalPackageDocument:
    """Two concurrent same-week Q16 (24/16/4) editions sharing one population."""
    first = build_analogous_q16_document(clock, options).model_dump(mode="json")
    second = build_analogous_q16_document(clock, options).model_dump(mode="json")
    entity_a = first["entities"][0]
    entity_b = second["entities"][0]
    entity_a["source_entity_id"] = "synthetic-concurrent-a"
    entity_a["payload"]["edition_id"] = "synthetic-concurrent-a"
    entity_a["payload"]["name"] = "Concurrent Open A"
    entity_a["payload"]["site_id"] = "site-concurrent-a"
    entity_b["source_entity_id"] = "synthetic-concurrent-b"
    entity_b["payload"]["edition_id"] = "synthetic-concurrent-b"
    entity_b["payload"]["name"] = "Concurrent Open B"
    entity_b["payload"]["site_id"] = "site-concurrent-a"
    first["package_id"] = "synthetic-concurrent-q16-pair"
    first["entities"] = [entity_a, entity_b]
    return CanonicalPackageDocument.model_validate(first)


@dataclass(frozen=True, slots=True)
class SqliteStoreSnapshot:
    branches: tuple[tuple[str, str, str], ...]
    revisions: tuple[tuple[str, str, int, str, str], ...]
    drafts: tuple[tuple[str, int, str, str, str], ...]
    blobs: tuple[tuple[str, str], ...]


def snapshot_sqlite_state(career: NativeCareer) -> SqliteStoreSnapshot:
    """Read-only SQLite snapshot of L5 branch heads, revisions, drafts, and blob contents."""
    with closing(career.sqlite()) as db:
        branches = tuple(
            db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
            ).fetchall()
        )
        revisions = tuple(
            (rid, bid, seq, root, hashlib.sha256(hdr).hexdigest())
            for rid, bid, seq, root, hdr in db.execute(
                "SELECT revision_id, branch_id, sequence, root, header FROM l5_revisions "
                "ORDER BY branch_id, sequence"
            ).fetchall()
        )
        drafts = tuple(
            (bid, seq, base_root, link, hashlib.sha256(body).hexdigest())
            for bid, seq, base_root, link, body in db.execute(
                "SELECT branch_id, seq, base_root, link, body FROM l5_drafts ORDER BY branch_id, seq"
            ).fetchall()
        )
        blobs = tuple(
            (digest, hashlib.sha256(body).hexdigest())
            for digest, body in db.execute(
                "SELECT digest, body FROM l5_blobs ORDER BY digest"
            ).fetchall()
        )
    return SqliteStoreSnapshot(branches=branches, revisions=revisions, drafts=drafts, blobs=blobs)


@dataclass(frozen=True, slots=True)
class NativeCareerConfig:
    players: int = 64
    seed: int = 802
    seasons: int = 2


def create_native_career(
    tmp_path: Path,
    document: CanonicalPackageDocument,
    label: str,
    *,
    config: NativeCareerConfig = NativeCareerConfig(),
) -> NativeCareer:
    """Create a real Gen II L5 SQLite career from a CanonicalPackageDocument."""
    source = tmp_path / f"{label}.json"
    db = tmp_path / f"{label}.sqlite"
    source.write_text(document.model_dump_json(), encoding="utf-8")
    args = (
        "create", db, "--edition-package", source, "--name", f"WC Reserve {label}",
        "--world", "official_fax_world", "--players", str(config.players),
        "--seed", str(config.seed), "--year", "2030", "--weeks", "61",
        "--offset", "37", "--seasons", str(config.seasons),
    )
    preview = run_cli(*args)
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    source.unlink()
    return NativeCareer(db, created)


def advance_to_draw_week(tour, *, draw_week: int = 8) -> None:
    """Advance a native tour career cleanly through decision slots to draw_week."""
    for week in range(1, draw_week):
        finish_due(tour, week)
        tour.step("transition", f"open-w{week + 1}")
        tour.save()
