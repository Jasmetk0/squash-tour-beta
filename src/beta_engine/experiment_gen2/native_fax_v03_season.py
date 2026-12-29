"""Native Gen II FAX v0.3 full-season package builder and Finals bridge.

Builds all 75 ordinary FAX v0.3 Q/Main editions into one versioned
``native_entry_portfolio_edition.v8`` CanonicalPackageDocument using the
existing reviewed preseason, round-schedule, point-profile, and wild-card
authorities, plus a deterministic native Finals (WTF, 8 players, 2x4 groups
BO3 + Semifinals/Final BO5) executor bound to real Season 1 L5Runtime state.

Provisional calibration markers (not final product AI/WC policy):
- Entry prestige uses relative category champion points (same provisional
  calibration as ``native_fax_v03_reference._automatic_policy``).
- Initial Main WC and Qualification WC allocations use explicit deterministic
  ordinal positions (``reviewed_initial_wc_field_positions.v1``).
- Finals group seed placement uses standard serpentine placement
  ``((1,1,1), (2,2,1), (3,1,2), (4,2,2))`` as required by ``FaxV03FinalsPlan``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from beta_engine.application.fax_reference_v03_entry_plan import (
    FAX_V03_DESIGN_FINGERPRINT,
    build_fax_v03_preseason_plan,
)
from beta_engine.application.fax_reference_v03_finals_plan import (
    FaxV03FinalsAdvancement,
    FaxV03InitialFinals,
    build_fax_v03_finals_plan,
)
from beta_engine.application.fax_reference_v03_ranking_points import (
    build_fax_v03_point_profile,
)
from beta_engine.application.fax_reference_v03_round_plan import (
    build_fax_v03_round_plan,
)
from beta_engine.core import DeterministicRng
from beta_engine.core.rng import SeedScope
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.calendar_groups import NativeGroupSlotSchedule
from beta_engine.experiment_gen2.native_finals_reservation import (
    KIND as FINALS_RESERVATION_KIND, NativeFinalsReservation, CHRONOLOGICAL_ORDER,
)
from beta_engine.domain.finals import (
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceResult,
    WorldTourFinalsRaceSnapshot,
    calculate_world_tour_finals_race,
)
from beta_engine.domain.matches import (
    MatchContext,
    MatchEngine,
    RetirementRule,
)
from beta_engine.domain.matches.models import MatchResult
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.models import HiddenCareerTraits, Player
from beta_engine.domain.rankings.calendar_official import CalendarRankingWeek
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
    canonical_hash,
)
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt,
    CalendarTourTransition,
    canonical_award_result,
    professional_ranking_players,
)
from beta_engine.domain.tournaments.configured_qmain import (
    GeneralConfiguredQMainGeometry,
)
from beta_engine.domain.tournaments.format_authority import (
    TournamentGroupRulesPolicy,
    TournamentGroupSeedPlacement,
)
from beta_engine.domain.tournaments.group_standings_authority import (
    TournamentGroupTieResolutionDecision,
)
from beta_engine.domain.tournaments.point_award_authority import (
    TournamentPhasePointComponent,
    TournamentPlayerPointAwardAuthority,
)
from beta_engine.experiment_gen2.fax_finals_race import winner as verified_winner
from beta_engine.experiment_gen2.history_lookup import read as read_history
from beta_engine.experiment_gen2.native_entry_portfolio import (
    FAX_V03_PORTFOLIO_KIND,
    SCOPE,
    reviewed_package,
)

CATEGORY_CODE_TO_WORLD_TOUR: dict[str, str] = {
    "B": "BRONZE",
    "S": "SILVER",
    "G": "GOLD",
    "P": "PLATINUM",
    "E": "EMERALD",
    "D": "DIAMOND",
    "WC": "WORLD_CHAMPIONSHIP",
}

DEFAULT_FINALS_SEED_PLACEMENTS: tuple[TournamentGroupSeedPlacement, ...] = tuple(
    TournamentGroupSeedPlacement(seed_number=seed, group_index=group, slot_index=slot)
    for seed, group, slot in ((1, 1, 1), (2, 2, 1), (3, 1, 2), (4, 2, 2))
)

# Shipped beside this module so that a packaged application needs no test tree.
DEFAULT_DESIGN_PATH = Path(__file__).resolve().with_name("fax_reference_season_v03.json")


def load_fax_v03_design(path: Path | None = None) -> dict[str, Any]:
    """Load the reviewed FAX v0.3 reference design and verify its fingerprint."""
    source = path or DEFAULT_DESIGN_PATH
    design = json.loads(source.read_text(encoding="utf-8"))
    if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
        raise ValueError("FAX v0.3 design file fingerprint differs from reviewed reference")
    return design


SEASON_EDITION_IDENTITY_POLICY = "fax_v03_season_index_edition_id.v1"


def _native_edition_id(template_id: str, season_index: int, *, qualified: bool) -> str:
    """Distinguish a recurring template from its Run-owned sporting Edition.

    The two-digit season index is absolute in the Run, not relative to the
    selected generation range. Keep v8 IDs within their existing grammar.
    """
    if not qualified:
        return template_id
    if type(season_index) is not int or not 1 <= season_index < 50:
        raise ValueError("Season-qualified FAX Finals requires Run season indices 1..49")
    prefix = "FAX-V03-"
    suffix = template_id.removeprefix(prefix)
    if (not template_id.startswith(prefix) or not suffix.isascii() or not suffix.isalnum()
            or suffix != suffix.upper() or not 2 <= len(suffix) <= 12):
        raise ValueError("Season-qualified FAX Edition requires its exact reviewed template ID")
    return f"{prefix}S{season_index:02d}X{suffix}"


def _reviewed_wc_positions(
    start: int,
    count: int,
    reserve_depth: int,
    *,
    label: str,
    reason: str,
    version: str,
) -> dict[str, Any]:
    if version not in ("v1", "v2"):
        raise ValueError("FAX v0.3 WC field position version must be 'v1' or 'v2'")
    if type(start) is not int or not 1 <= start <= 1024:
        raise ValueError("FAX v0.3 WC start position must be an integer in 1..1024")
    if type(count) is not int or not 1 <= count <= 128:
        raise ValueError("FAX v0.3 WC nominee count must be an integer in 1..128")
    if type(reserve_depth) is not int or not 0 <= reserve_depth <= 128:
        raise ValueError("FAX v0.3 WC reserve_depth must be an integer in 0..128")
    payload: dict[str, Any] = {
        "schema_version": f"reviewed_initial_wc_field_positions.{version}",
        "nominees": [start + offset for offset in range(count)],
        "reserve_order": [start + count + offset for offset in range(reserve_depth)],
        "explicitly_unavailable": [],
        "operator_label": label,
        "audit_reason": reason,
    }
    if version == "v2":
        payload["max_reserve_count"] = reserve_depth
    return payload


def build_fax_v03_ordinary_portfolio_document(
    design: dict[str, Any],
    clock: RunCalendar,
    *,
    target_season_index: int = 1,
    reserve_depth: int = 32,
    decision_slots_per_week: int = 1,
    season_qualified_ids: bool = False,
    wc_field_position_version: str = "v1",
) -> CanonicalPackageDocument:
    """Build all 75 ordinary FAX v0.3 editions as a native v8 EntryPortfolio document.

    The default retains the original single-season package byte-for-byte.
    Season-qualified IDs and ``wc_field_position_version="v2"`` are opt-in for
    new source construction.
    """
    if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
        raise ValueError("FAX v0.3 design differs from reviewed reference fingerprint")
    if clock.weeks_per_year != 61 or clock.season_start_year_week != 37:
        raise ValueError("FAX v0.3 requires W=61 and season_start_year_week=37")
    if target_season_index < 1 or target_season_index >= clock.season_count:
        raise ValueError("FAX v0.3 preseason announcement requires target_season_index >= 1")

    preseason = build_fax_v03_preseason_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    rounds = build_fax_v03_round_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    rounds_by_id = {row.event_id: row for row in rounds.ordinary}
    entry_by_id = {row.event_id: row for row in preseason.ordinary}
    sample_payload = reviewed_package(clock).entities[0].payload

    # Provisional relative prestige from champion points (same as native_fax_v03_reference).
    category_points: dict[str, int] = {}
    for row in design["editions"]:
        cat = CATEGORY_CODE_TO_WORLD_TOUR[row["category_code"]]
        pts = design["main_ranking_points"][row["main_points_profile"]]["champion"]
        prior = category_points.setdefault(cat, pts)
        if prior != pts:
            raise ValueError(f"Inconsistent champion points for category {cat}")
    max_pts = max(category_points.values())
    category_prestige = {cat: pts / max_pts for cat, pts in sorted(category_points.items())}

    entities: list[PackageEntity] = []
    for row in design["editions"]:
        raw_id = row["id"]
        template_id = f"FAX-V03-{raw_id}"
        eid = _native_edition_id(template_id, target_season_index, qualified=season_qualified_ids)
        ep = entry_by_id[template_id]
        rp = rounds_by_id[template_id]
        pp = build_fax_v03_point_profile(design=design, event_id=template_id)
        point_table = {**dict(pp.main_points), **dict(pp.qualification_points)}
        shape = GeneralConfiguredQMainGeometry(
            main_entrants=row["main_draw_size"],
            qualification_entrants=row["qualification_draw_size"],
            qualifier_spots=row["qualifier_spots"],
        )
        q_slots = [r.slot for r in rp.schedule.qualification]
        m_slots = [r.slot for r in rp.schedule.main]
        dm = row["main_direct_slots"]
        mw = row["main_wild_cards"]
        qd = row["qualification_direct_slots"]
        qw = row["qualification_wild_cards"]

        payload = dict(sample_payload)
        tuning = dict(sample_payload["tuning"])
        tuning["category_prestige"] = category_prestige
        payload.update(
            schema_version=FAX_V03_PORTFOLIO_KIND,
            edition_id=eid,
            category=CATEGORY_CODE_TO_WORLD_TOUR[row["category_code"]],
            name=f"FAX World Tour {raw_id}",
            announcement_week=preseason.announcement.model_dump(mode="json"),
            draw_week=ep.draw.model_dump(mode="json"),
            week=rp.schedule.main[-1].week.model_dump(mode="json"),
            entry_timing=ep.timing.model_dump(mode="json"),
            geometry=shape.model_dump(mode="json"),
            qualification_slots=q_slots,
            main_slots=m_slots,
            round_schedule=rp.schedule.model_dump(mode="json"),
            point_table=point_table,
            tuning=tuning,
            decision_slots_per_week=decision_slots_per_week,
            reviewed_initial_main_wild_cards=_reviewed_wc_positions(
                dm + 1, mw, reserve_depth,
                label="FAX v0.3 provisional ordinal review",
                reason=f"Deterministic initial Main WC ordinal positions for {eid}",
                version=wc_field_position_version,
            ),
            reviewed_initial_qualification_wild_cards=_reviewed_wc_positions(
                qd + 1, qw, reserve_depth,
                label="FAX v0.3 provisional ordinal review",
                reason=f"Deterministic initial Qualification WC ordinal positions for {eid}",
                version=wc_field_position_version,
            ),
        )
        entities.append(
            PackageEntity(
                source_entity_id=eid,
                entity_kind=FAX_V03_PORTFOLIO_KIND,
                entity_schema_version=8,
                scope=SCOPE,
                payload=payload,
            )
        )

    entities.sort(key=lambda e: e.source_entity_id)
    return CanonicalPackageDocument(
        package_type=PackageType.CATEGORY,
        package_id="fax-reference-v03-ordinary-portfolio",
        source_version=1,
        explicit_scope=(SCOPE,),
        provenance={
            "adapter": FAX_V03_PORTFOLIO_KIND,
            "design_fingerprint": FAX_V03_DESIGN_FINGERPRINT,
            "target_season_index": target_season_index,
            "calibration": "provisional_champion_points_relative_prestige_and_ordinal_wc",
            **({"edition_identity_policy": SEASON_EDITION_IDENTITY_POLICY} if season_qualified_ids else {}),
            **({"wc_field_position_policy": "reviewed_initial_wc_field_positions.v2"}
               if wc_field_position_version == "v2" else {}),
        },
        entities=tuple(entities),
    )



def build_fax_v03_portfolio_document(
    design: dict[str, Any], clock: RunCalendar, *, target_season_index: int = 1,
    reserve_depth: int = 32, decision_slots_per_week: int = 1,
    simulation_seed: int = 203055, topology_seed: int = 180,
    chronological_closure: bool = False,
    season_qualified_ids: bool = False,
    seed_placements: tuple[TournamentGroupSeedPlacement, ...] = DEFAULT_FINALS_SEED_PLACEMENTS,
    wc_field_position_version: str = "v1",
) -> CanonicalPackageDocument:
    """All 76 owned reservations; Finals remain inert until authenticated admission.

    The ordinary-only builder keeps its exact existing package identity.
    Both paths reuse the reviewed reference planner, not a second calendar.
    """
    ordinary = build_fax_v03_ordinary_portfolio_document(
        design, clock, target_season_index=target_season_index,
        reserve_depth=reserve_depth, decision_slots_per_week=decision_slots_per_week,
        season_qualified_ids=season_qualified_ids,
        wc_field_position_version=wc_field_position_version,
    )
    preseason = build_fax_v03_preseason_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    plan = build_fax_v03_finals_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    reservation = plan.reservation
    positions = tuple(day.position for day in (*reservation.group_rounds, reservation.semifinals, reservation.final))
    if (any(position.week != preseason.finals_race_cutoff for position in positions)
            or preseason.finals_event_id != reservation.event_id):
        raise ValueError("Native Finals v1 requires the exact same-week reservation and Race cutoff")
    finals = NativeFinalsReservation(
        edition_id=_native_edition_id(reservation.event_id, target_season_index, qualified=season_qualified_ids),
        name="FAX World Tour Finals",
        announcement_week=preseason.announcement, week=positions[-1].week,
        cutoff_week=preseason.finals_race_cutoff, best_n=plan.best_n,
        eligible_categories=plan.eligible_categories, direct_entry_event_ids=tuple(sorted(
            _native_edition_id(eid, target_season_index, qualified=season_qualified_ids)
            for eid in plan.direct_entry_event_ids
        )),
        group_count=plan.group_count, group_size=plan.group_size,
        seed_slots_per_group=plan.seed_slots_per_group, seed_placements=seed_placements,
        advancing_per_group=plan.advance_per_group, crossings=plan.crossings,
        group_best_of=plan.group_best_of, group_rules_default_best_of=5,
        knockout_best_of=plan.knockout_best_of, group_win_points=plan.group_win_points,
        knockout_points=dict(plan.knockout_points), validity_weeks=clock.weeks_per_year,
        slot_schedule=NativeGroupSlotSchedule(
            group_slots=tuple(day.position.slot for day in reservation.group_rounds),
            knockout_slots=(reservation.semifinals.position.slot, reservation.final.position.slot),
        ),
        simulation_seed=simulation_seed, topology_seed=topology_seed,
        portfolio_order_policy=CHRONOLOGICAL_ORDER if chronological_closure else None,
    )
    entity = PackageEntity(
        source_entity_id=finals.edition_id, entity_kind=FINALS_RESERVATION_KIND,
        entity_schema_version=1, scope=SCOPE, payload=finals.model_dump(mode="json"),
    )
    return CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="fax-reference-v03-portfolio-with-finals",
        source_version=1, explicit_scope=(SCOPE,),
        provenance={**ordinary.provenance, "finals_adapter": FINALS_RESERVATION_KIND,
                    "finals_seed_placement": "provisional_explicit_reviewed_placement"},
        entities=tuple(sorted((*ordinary.entities, entity), key=lambda item: item.source_entity_id)),
    )



def build_fax_v03_multi_season_portfolio_document(
    design: dict[str, Any], clock: RunCalendar, *,
    first_season_index: int = 1, season_count: int = 2,
    reserve_depth: int = 32, decision_slots_per_week: int = 1,
    simulation_seed: int = 203055, topology_seed: int = 180,
    seed_placements: tuple[TournamentGroupSeedPlacement, ...] = DEFAULT_FINALS_SEED_PLACEMENTS,
    wc_field_position_version: str = "v1",
) -> CanonicalPackageDocument:
    """Compose the reviewed recurring template into one immutable native source.

    A real preceding preseason is required. Each season retains its own
    publication, Entry, round schedule, Race cutoff and direct-winner IDs.
    No season is appended to an existing Saved Run and no source is simulated
    during construction. New hybrid portfolios always close chronologically.
    """
    if (type(first_season_index) is not int or type(season_count) is not int
            or first_season_index < 1 or season_count < 2
            or first_season_index + season_count > min(clock.season_count, 50)):
        raise ValueError("Multi-season FAX requires at least two consecutive in-horizon seasons in indices 1..49")
    indices = range(first_season_index, first_season_index + season_count)
    documents = tuple(build_fax_v03_portfolio_document(
        design, clock, target_season_index=index, reserve_depth=reserve_depth,
        decision_slots_per_week=decision_slots_per_week,
        simulation_seed=simulation_seed, topology_seed=topology_seed,
        chronological_closure=True, season_qualified_ids=True, seed_placements=seed_placements,
        wc_field_position_version=wc_field_position_version,
    ) for index in indices)
    return CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="fax-reference-v03-multi-season-portfolio",
        source_version=1, explicit_scope=(SCOPE,),
        provenance={
            "adapter": "fax_v03_multi_season_portfolio.v1",
            "design_fingerprint": FAX_V03_DESIGN_FINGERPRINT,
            "edition_identity_policy": SEASON_EDITION_IDENTITY_POLICY,
            "portfolio_order_policy": CHRONOLOGICAL_ORDER,
            "target_season_indices": list(indices),
            "season_source_fingerprints": [
                {"season_index": index, "source_fingerprint": document.source_fingerprint}
                for index, document in zip(indices, documents, strict=True)
            ],
            "calibration": documents[0].provenance["calibration"],
            "finals_seed_placement": documents[0].provenance["finals_seed_placement"],
            **({"wc_field_position_policy": "reviewed_initial_wc_field_positions.v2"}
               if wc_field_position_version == "v2" else {}),
        },
        entities=tuple(sorted(
            (entity for document in documents for entity in document.entities),
            key=lambda entity: entity.source_entity_id,
        )),
    )


@dataclass(frozen=True, slots=True)
class FaxV03FinalsExecutionSummary:
    event_id: str
    race_snapshot: WorldTourFinalsRaceSnapshot
    initial: FaxV03InitialFinals
    group_results: tuple[MatchResult, ...]
    advancement: FaxV03FinalsAdvancement
    knockout_results: tuple[MatchResult, ...]
    ranking_awards: tuple[tuple[str, tuple[TournamentPhasePointComponent, ...], int], ...]
    champion_player_id: str
    finalist_player_id: str
    tie_break_decisions_used: tuple[TournamentGroupTieResolutionDecision, ...]

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "race_fingerprint": self.race_snapshot.fingerprint,
            "selection_fingerprint": self.initial.selection.fingerprint,
            "draw_fingerprint": self.initial.draw.fingerprint,
            "standings_fingerprint": self.advancement.standings.fingerprint,
            "bracket_fingerprint": self.advancement.bracket.fingerprint,
            "selected_player_ids": [p.player_id for p in self.initial.selection.participants],
            "direct_entry_winner_player_ids": [
                p.player_id
                for p in self.initial.selection.participants
                if p.direct_entry_event_ids
            ],
            "group_match_count": len(self.group_results),
            "knockout_match_count": len(self.knockout_results),
            "champion_player_id": self.champion_player_id,
            "finalist_player_id": self.finalist_player_id,
            "tie_break_decisions_count": len(self.tie_break_decisions_used),
            "awards": [
                {"player_id": pid, "total_points": total, "components": len(comps)}
                for pid, comps, total in self.ranking_awards
            ],
        }


def _player_from_sporting_record(record, identity) -> Player:
    attr_map = dict(record.attributes)
    attributes = {name: attr_map[name] for name in CANONICAL_PLAYER_ATTRIBUTES}
    return Player(
        player_id=record.player_id,
        full_name=f"{identity.first_name} {identity.last_name}",
        nationality=identity.country_code,
        birth_year=identity.birth_year,
        handedness=identity.handedness,
        height_cm=identity.height_cm,
        weight_kg=identity.weight_kg,
        attributes=attributes,
        current_form=record.current_form,
        long_term_form_norm=record.long_term_form_norm,
        match_sharpness=record.match_sharpness,
        long_term_fatigue=record.long_term_fatigue,
        hidden_traits=HiddenCareerTraits(
            potential_ovr=record.potential_ovr,
            development_timing=record.development_timing,
            durability=record.durability,
            injury_proneness=record.injury_proneness,
            consistency=record.consistency,
            clutch_factor=record.clutch_factor,
            work_ethic=record.work_ethic,
        ),
    )


def _saved_records(rt, sequence, active, model):
    """Read closed records with content authentication and signed active records."""
    for digest in rt.closed[sequence].element_digests(rt.sink):
        yield model.model_validate_json(read_history(rt.sink, digest))
    yield from active


def _collect_confirmed_ordinary_editions(rt, required_ids: set[str]) -> dict[str, dict[str, Any]]:
    played: dict[str, dict[str, Any]] = {}
    for rec in _saved_records(rt, "tour.receipts", rt.signed.receipts, CalendarTourReceipt):
        for eid, result in rec.result.get("completed_editions", {}).items():
            if eid not in required_ids:
                continue
            if eid in played:
                raise ValueError(f"Duplicate terminal receipt for {eid}")
            played[eid] = result
    if set(played) != required_ids:
        raise ValueError(f"Missing terminal receipts: {sorted(required_ids - played.keys())}")
    return played


def _cutoff_inputs(rt, cutoff_week, cutoff_ordinal):
    rt._check_head()
    if rt.pending or rt.state != rt.signed or rt.signed.week.ordinal != cutoff_ordinal:
        raise ValueError("Finals bridge requires a clean Saved at the exact cutoff week")
    life, _ = rt.history_at(cutoff_ordinal)
    official = rt.ranking_at(cutoff_ordinal)
    transitions = [
        t for t in _saved_records(rt, "tour.transitions", rt.signed.transitions, CalendarTourTransition)
        if t.target_week.ordinal == cutoff_ordinal
    ]
    if len(transitions) != 1:
        raise ValueError("Missing or duplicate authentic cutoff transition")
    transition = transitions[0]
    if (
        life.week != transition.target_week or not life.policy.requires_turn_pro
        or official is None or transition.ranking_fingerprint != official.fingerprint
        or (official.week.season_index, official.week.week) != (cutoff_week.season_index, cutoff_week.week)
        or any((value.run_id, value.branch_id) != (rt.run_id, rt.branch_id) for value in (life, official))
    ):
        raise ValueError("Invalid cutoff lifecycle, owner or official ranking")
    return life, official, transition


def _checked_race_awards(rt, eid, terminal, contributions, term_week, target_season_index,
                         expected_category, expected_points):
    """Require the full terminal field and exact published contribution for every award."""
    authority = rt.history_edition(eid)
    if authority is None or not authority.result_confirmed or not authority.canonical_binding:
        raise ValueError(f"Missing confirmed canonical Edition {eid}")
    binding = authority.canonical_binding
    event = binding.source_event
    week = authority.edition.week
    if (
        (authority.draw.run_id, authority.draw.branch_id) != (rt.run_id, rt.branch_id)
        or (week.season_index, week.week) != (target_season_index, term_week)
        or (event.event_id, event.category, event.end_season_week, event.tour_level)
            != (eid, expected_category, term_week, "WORLD_TOUR")
        or authority.edition.point_table != expected_points
        or not authority.edition.ranked
        or not authority.tournament_fingerprint
        or terminal.get("fingerprint") != authority.tournament_fingerprint
    ):
        raise ValueError(f"Detached or ineligible terminal Edition {eid}")
    draw = binding.draw_input
    entrants = {*draw.direct_main_player_ids, *draw.wild_card_player_ids, *draw.qualification_player_ids}
    awards = tuple(TournamentPlayerPointAwardAuthority.model_validate_json(json.dumps(a))
                   for a in terminal.get("prepared_awards", ()))
    if not entrants or len(awards) != len(entrants) or {a.player_id for a in awards} != entrants:
        raise ValueError(f"Awards do not cover the field of {eid} exactly once")
    for award in awards:
        expected = canonical_award_result(
            authority, award, edition_id=eid,
            completed=CalendarRankingWeek(season_index=target_season_index, week=term_week),
            published=CalendarRankingWeek(season_index=target_season_index, week=term_week + 1),
        )
        if contributions.pop((eid, award.player_id), None) != expected:
            raise ValueError(f"Missing or mismatched published contribution for {eid}/{award.player_id}")
    return authority, awards


def execute_fax_v03_finals_from_runtime(
    rt,
    design: dict[str, Any],
    *,
    target_season_index: int = 1,
    command_id: str = "fax-v03-finals-sw55",
    topology_seed: int = 180,
    match_seed: int = 203055,
    seed_placements: tuple[TournamentGroupSeedPlacement, ...] = DEFAULT_FINALS_SEED_PLACEMENTS,
    admin_decisions: tuple[TournamentGroupTieResolutionDecision, ...] = (),
) -> FaxV03FinalsExecutionSummary:
    """Execute the 76th tournament (FAX v0.3 Finals, WTF) from real Season 1 L5 state.

    Reads all confirmed ordinary Season 1 editions, the SW55 cutoff Official Ranking
    and Lifecycle from ``rt``, computes the canonical Best-15 Race and direct-winner
    selection, builds the 2x4 BO3 group + BO5 knockout draw via ``FaxV03FinalsPlan``,
    plays all 15 matches via ``MatchEngine`` + ``DeterministicRng``, and projects
    the hybrid Finals ranking awards.
    """
    clock = rt.clock
    plan = build_fax_v03_finals_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    cutoff_week = plan.cutoff_week
    cutoff_ordinal = target_season_index * clock.weeks_per_year + (cutoff_week.week - 1)

    life, official, cutoff_transition = _cutoff_inputs(rt, cutoff_week, cutoff_ordinal)
    cutoff_transition_fp = canonical_hash(cutoff_transition.model_dump(mode="json"))

    race_cmd = plan.race_command(
        run_id=rt.run_id, branch_id=rt.branch_id, command_id=f"{command_id}-race",
    )
    race_config = WorldTourFinalsRaceConfiguration(
        run_id=race_cmd.run_id,
        branch_id=race_cmd.branch_id,
        finals_event_id=race_cmd.finals_event_id,
        target_season_index=race_cmd.target_season_index,
        best_n=race_cmd.best_n,
        eligible_categories=race_cmd.eligible_categories,
        cutoff_week=race_cmd.cutoff_week,
        cutoff_official_ranking_fingerprint=official.fingerprint,
        cutoff_transition_fingerprint=cutoff_transition_fp,
        calendar_content_fingerprint=canonical_hash(design),
        adopted_by_command_id=race_cmd.command_id,
    )

    players = tuple(
        WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
        for p in professional_ranking_players(life, before=life.week)
    )

    if not {row.player_id for row in official.rows} <= {p.player_id for p in players}:
        raise ValueError("Official publication has a foreign player")
    terminal_weeks = dict(plan.ordinary_terminal_weeks)
    categories = {
        f"FAX-V03-{row['id']}": CATEGORY_CODE_TO_WORLD_TOUR[row["category_code"]]
        for row in design["editions"]
    }
    race_results: list[WorldTourFinalsRaceResult] = []
    direct_sources: list[Any] = []
    owned_specs = {spec.edition_id: spec for spec in rt.native_qmain.editions}
    if not set(terminal_weeks) <= owned_specs.keys():
        raise ValueError("Missing owned FAX ordinary Edition definitions")
    played_map = _collect_confirmed_ordinary_editions(rt, set(terminal_weeks))
    published = [
        row for row in rt.ranking_results(rt.state, rt.cp, life.week, clock)
        if row.edition_id in terminal_weeks and row.completed_week.season_index == target_season_index
    ]
    contributions = {(row.edition_id, row.player_id): row for row in published}
    if len(contributions) != len(published):
        raise ValueError("Duplicate published contribution in Finals Race")

    for eid, term_week in sorted(terminal_weeks.items()):
        profile = build_fax_v03_point_profile(design=design, event_id=eid)
        authority, awards = _checked_race_awards(
            rt, eid, played_map[eid], contributions, term_week, target_season_index,
            categories[eid], {**dict(profile.main_points), **dict(profile.qualification_points)},
        )
        spec = owned_specs[eid]
        binding = authority.canonical_binding
        if (binding.source_event != spec.source_event()
                or binding.calendar_projection_fingerprint != spec.fingerprint
                or binding.schedule != spec.schedule()):
            raise ValueError(f"Finals source differs from the owned Edition {eid}")
        for award in awards:
            race_results.append(WorldTourFinalsRaceResult(
                run_id=rt.run_id,
                branch_id=rt.branch_id,
                event_id=eid,
                edition_id=eid,
                completed_week=RankingWeek(season_index=target_season_index, week=term_week),
                player_id=award.player_id,
                race_points=award.race_points_awarded,
                source_award_fingerprint=award.award_fingerprint,
            ))

        if eid in plan.direct_entry_event_ids:
            _, winner_pid = verified_winner(rt, eid, played_map[eid])
            comp_week = RankingWeek(season_index=target_season_index, week=term_week)
            pub_week = RankingWeek(season_index=target_season_index, week=term_week + 1)
            res_fp = authority.tournament_fingerprint
            # This adapter is an experimental proposal, not a persisted Finals authority.
            canon_result = SimpleNamespace(
                run_id=rt.run_id, branch_id=rt.branch_id, event_id=eid,
                completed_week=comp_week, fingerprint=res_fp, champion_player_id=winner_pid,
            )
            direct_sources.append(SimpleNamespace(
                binding=SimpleNamespace(
                    run_id=rt.run_id, branch_id=rt.branch_id, event_id=eid,
                    completed_week=comp_week, first_publication_week=pub_week,
                    expected_result_fingerprint=res_fp,
                ),
                canonical_result=canon_result,
            ))
    if contributions:
        raise ValueError("Unexpected published contributions in Finals Race")

    race_snapshot = calculate_world_tour_finals_race(
        WorldTourFinalsRaceInput(
            run_id=rt.run_id,
            branch_id=rt.branch_id,
            target_season_index=target_season_index,
            cutoff_week=race_config.cutoff_week,
            cutoff_official_ranking_fingerprint=race_config.cutoff_official_ranking_fingerprint,
            eligibility_fingerprint=race_config.eligibility_fingerprint,
            policy_id=race_config.policy_id,
            best_n=race_config.best_n,
            players=players,
            eligible_results=tuple(race_results),
        )
    )

    selection = plan.select_initial_field(
        configuration=race_config,
        race=race_snapshot,
        sources=tuple(direct_sources),
        command_id=f"{command_id}-select",
    )
    rules = TournamentGroupRulesPolicy(
        run_id=rt.run_id,
        branch_id=rt.branch_id,
        effective_from_season_index=0,
        default_match_best_of=5,
        adopted_by_command_id=f"{command_id}-rules",
    )
    initial = plan.prepare_initial_draw(
        selection=selection,
        rules=rules,
        seed_placements=seed_placements,
        command_id=f"{command_id}-draw",
        topology_seed=topology_seed,
    )

    # Project real MatchEngine participants per match via canonical native_projections.
    from beta_engine.domain.players.calendar_canonical_match import (
        canonical_participant,
    )
    from beta_engine.domain.players.calendar_native_competition import (
        native_projections,
    )

    baseline = SimpleNamespace(players=rt.cp.players, fingerprint=rt.cp.fingerprint)
    prospect_source = rt.source if rt.source is not None else SimpleNamespace(records=())
    base_rng = DeterministicRng(match_seed)

    def _play(match_id: str, player_a_id: str, player_b_id: str, best_of: int) -> MatchResult:
        proj_a, proj_b = native_projections(
            baseline, rt.world, life, prospect_source, (player_a_id, player_b_id),
        )
        ctx = MatchContext(
            match_id=match_id,
            player_a=canonical_participant(proj_a),
            player_b=canonical_participant(proj_b),
            best_of=best_of,
            games_to=11,
            win_by=2,
            retirement_rule=RetirementRule(),
        )
        match_rng = DeterministicRng(
            base_rng.derive(SeedScope.MATCH, "fax-v03-finals", match_id)
        )
        return MatchEngine(match_rng).simulate(ctx)

    group_by_id = {m.match_id: m for m in initial.draw.schedule.matches}
    group_results = tuple(
        _play(pos.match_id, group_by_id[pos.match_id].top_player_id, group_by_id[pos.match_id].bottom_player_id, pos.best_of)
        for pos in initial.group_positions
    )

    # Unresolved ties require a real operator decision under the reviewed rules.
    advancement = initial.advance_from_group_results(
        results=group_results,
        command_id=f"{command_id}-advance",
        admin_decisions=admin_decisions,
    )

    ko_by_id = {m.match_id: m for m in advancement.bracket.matches}
    ko_results_by_id: dict[str, MatchResult] = {}
    ko_results: list[MatchResult] = []
    for pos in advancement.positions:
        m = ko_by_id[pos.match_id]
        pids = []
        for src in m.participant_sources:
            if src.startswith("player:"):
                pids.append(src.removeprefix("player:"))
            elif src.startswith("winner:"):
                pids.append(ko_results_by_id[src.removeprefix("winner:")].winner_player_id)
            else:
                raise ValueError(f"Unsupported Finals KO source: {src}")
        res = _play(pos.match_id, pids[0], pids[1], pos.best_of)
        ko_results_by_id[pos.match_id] = res
        ko_results.append(res)

    raw_components = initial.preview_normal_point_components(
        advancement=advancement,
        knockout_results=tuple(ko_results),
    )
    ranking_awards = tuple(
        (pid, comps, sum(c.points_awarded for c in comps))
        for pid, comps in raw_components
    )
    final_res = ko_results[-1]
    return FaxV03FinalsExecutionSummary(
        event_id=plan.reservation.event_id,
        race_snapshot=race_snapshot,
        initial=initial,
        group_results=group_results,
        advancement=advancement,
        knockout_results=tuple(ko_results),
        ranking_awards=ranking_awards,
        champion_player_id=final_res.winner_player_id,
        finalist_player_id=final_res.loser_player_id,
        tie_break_decisions_used=admin_decisions,
    )
