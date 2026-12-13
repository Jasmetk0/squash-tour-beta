"""Week-one root for the exact FAX pair. No exhibition week before W1."""

import base64
import json
import zlib
from dataclasses import dataclass

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.fax_opening_draw import build_draws, require_document
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    document,
    opening_events,
)
from beta_engine.application.native_canonical_draw_adoption import (
    edition_from_saved_plan,
    require_professional_saved_draw,
)
from beta_engine.application.prestart_draw import verify_saved_participation
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.finals.race import (
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    calculate_world_tour_finals_race,
)
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarInitialProfessionalIdentity,
)
from beta_engine.domain.players.calendar_native_competition import terminal_players
from beta_engine.domain.players.sporting import (
    PlayerSportingBootstrapPolicy,
    PlayerSportingRecord,
)
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
    CalendarRankingPlayer,
    CalendarRankingRow,
    CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import (
    FrozenInput,
    RankingWeek,
    ranking_order_key,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalSlot,
    accept_slot,
    freeze_slot,
    global_replay_projection_scope,
    next_schedule,
)
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    edition_results,
)
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
)
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    FaxReferencePlayerDraw,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    completed_canonical_result,
)
from beta_engine.domain.tournaments.prestart_entry import (
    canonical_announcement_week,
    confirmed_binding,
)
from beta_engine.infrastructure.db.player_health_state import load_saved_health

RESULTS = "fax-opening-results-v1"


@dataclass(frozen=True)
class OpeningTour:
    run_id: str
    branch_id: str
    week: RunWeekPosition
    lifecycle_fingerprint: str
    editions: tuple[CalendarEditionAuthority, ...]


class OpeningCheckpoint(FrozenInput):
    """The first shared slot starts with the generated players and Saved fresh health."""

    players: tuple[PlayerSportingRecord, ...]
    events: tuple[GlobalSlot, ...] = ()
    fingerprint: str

    @property
    def played_continuations(self):
        return tuple(m for s in self.events for m in s.accepted)


@dataclass(frozen=True)
class OpeningIntake:
    # No later prospect cohort can play an opening Draw.
    records: tuple = ()


def opening_schedule(source):
    rounds = source.draw.qualification_brackets[0].bracket_size.bit_length() - 1
    return NativeCanonicalRoundSchedule(
        qualification=tuple(range(1, rounds + 1)), main=(4, 5, 6, 7, 8)
    )


def _reviewed_draw(packages, expected, event, source_fp, projection):
    (row,) = [
        e.payload
        for e in packages.entities
        if e.source_package_id == expected.package_id
        and e.source_entity_id == "draw-" + event.event_id
    ]
    return FaxReferencePlayerDraw.model_validate_json(
        json.dumps(
            {
                "run_package_state_fingerprint": source_fp,
                "calendar_projection_fingerprint": projection.fingerprint,
                "source_event": event.model_dump(mode="json"),
                "draw_input": row["draw_input"],
                "draw": row["draw"],
            }
        )
    )


def _saved_edition(source, revision, life, event):
    plan = freeze_knockout_feeder_plan(
        source=source,
        source_saved_revision_id=revision.revision_id,
        source_saved_content_hash=revision.content_hash,
        calendar=life.week.calendar,
    )
    schedule = opening_schedule(source)
    binding = NativeCanonicalDrawBinding.from_plan(plan, schedule)
    edition = edition_from_saved_plan(
        plan,
        binding,
        life.week,
        canonical_announcement_week(binding),
        "adopt-" + event.event_id,
    )
    verify_saved_participation(revision.payload, edition, life)
    return edition


def _tour(revision, packages, world, life):
    expected = build_draws(revision.payload, packages, world, life)
    require_document(packages, expected)
    projection = CalendarPackageRunAdapter.project_calendar(
        packages, package_id=CALENDAR
    )
    editions = []
    source_fp = packages.fingerprint
    for event, entity, _ in opening_events(packages, life.week):
        source = _reviewed_draw(packages, expected, event, source_fp, projection)
        editions.append(_saved_edition(source, revision, life, event))
        publication = confirmed_binding(packages, entity, life.week).publication
    tour = OpeningTour(
        life.run_id, life.branch_id, life.week, life.fingerprint, tuple(editions)
    )
    for edition in editions:
        require_professional_saved_draw(edition, tour, life)
    return tour, publication


def _slot_checkpoint(checkpoint, played):
    if played.remaining or not played.accepted:
        raise ValueError("Incomplete opening slot")
    return checkpoint.model_copy(
        update={
            "players": terminal_players(checkpoint.players, played.accepted),
            "fingerprint": canonical_hash(
                {
                    "previous": checkpoint.fingerprint,
                    "slot": played.snapshot_fingerprint,
                    "accepted": [
                        m.model_dump(mode="json") for m in played.accepted
                    ],
                }
            ),
        }
    )


def _play(tour, world, life, health, head):
    bootstrap = PlayerSportingBootstrapPolicy.model_validate(
        world.initial_turn_pro.sporting_bootstrap_policy
    )
    checkpoint = OpeningCheckpoint(
        players=tuple(derive_bootstrap_record(p, bootstrap) for p in world.players),
        fingerprint=canonical_hash(
            {
                "population": world.fingerprint,
                "life": life.fingerprint,
                "health": health.fingerprint,
                "head": head,
            }
        ),
    )
    with global_replay_projection_scope():
        while next_schedule(tour, checkpoint)[0] is not None:
            slot = freeze_slot(
                tour,
                checkpoint,
                world=world,
                lifecycle=life,
                health=health,
                source=OpeningIntake(),
                head=head,
            )
            checkpoint, played = accept_slot(checkpoint, slot)
            checkpoint = _slot_checkpoint(checkpoint, played)
    return checkpoint


def opening_ranking(life, publication):
    # Carry YW31 ranks forward with no intervening results. Later professionals
    # enter the zero-point list with their Saved stable tokens.
    policy = publication.policy
    previous = {r.player_id: r.rank for r in publication.rows}
    pros = [
        p for p in life.players if isinstance(p, CalendarInitialProfessionalIdentity)
    ]
    ordered = sorted(
        pros, key=lambda p: ranking_order_key(p, (), previous, policy.best_n)
    )
    week = CalendarRankingWeek(season_index=0, week=1)
    w1 = CalendarOfficialRankingSnapshot(
        run_id=life.run_id,
        branch_id=life.branch_id,
        run_calendar=life.week.calendar.to_metadata(),
        week=week,
        policy=policy,
        input_fingerprint=canonical_hash(
            {"publication": publication.fingerprint, "life": life.fingerprint}
        ),
        rows=tuple(
            CalendarRankingRow(
                rank=i, player_id=p.player_id, points=0, counted_results=()
            )
            for i, p in enumerate(ordered, 1)
        ),
    )
    return w1


def _publish(life, publication, results):
    w1 = opening_ranking(life, publication)
    week = w1.week
    policy = publication.policy
    pros = [
        p for p in life.players if isinstance(p, CalendarInitialProfessionalIdentity)
    ]
    players = tuple(
        CalendarRankingPlayer(
            player_id=p.player_id,
            tie_break_token=p.tie_break_token,
            tour_entry_week=week,
        )
        for p in pros
    )
    following = calculate_calendar_official_ranking(
        run_id=life.run_id,
        branch_id=life.branch_id,
        run_calendar=life.week.calendar,
        week=CalendarRankingWeek(season_index=0, week=2),
        policy=policy,
        players=players,
        results=tuple(results),
        previous=w1,
    )
    credited = {r.player_id: r for row in following.rows for r in row.counted_results}
    if len(credited) != len(results) or any(
        credited.get(r.player_id) != r for r in results
    ):
        raise ValueError(
            "Next Official publication must count every opening result exactly once"
        )
    return w1, following


def _initial_race(life, opening):
    """Season starts empty. No assumption about future event eligibility."""
    return calculate_world_tour_finals_race(
        WorldTourFinalsRaceInput(
            run_id=life.run_id,
            branch_id=life.branch_id,
            target_season_index=0,
            cutoff_week=RankingWeek(season_index=0, week=1),
            cutoff_official_ranking_fingerprint=opening.fingerprint,
            eligibility_fingerprint=canonical_hash(
                {"opening": opening.fingerprint, "results": []}
            ),
            policy_id="fax-opening-empty-race.v1",
            best_n=opening.policy.best_n,
            players=tuple(
                WorldTourFinalsRacePlayer(
                    player_id=p.player_id, tie_break_token=p.tie_break_token
                )
                for p in life.players
                if isinstance(p, CalendarInitialProfessionalIdentity)
            ),
            eligible_results=(),
        )
    )


def _match_log(slot, replay):
    # Store every accepted rally. Bound decoding to the size of the replay and
    # compare the content even across different zlib implementations.
    raw = json.dumps(
        [m.model_dump(mode="json") for m in slot.accepted],
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    if replay is None:
        return base64.b64encode(zlib.compress(raw, 3)).decode("ascii")
    encoded = replay[f"slot-{slot.number}"]["matches_zlib_base64"]
    decoder = zlib.decompressobj()
    try:
        log = decoder.decompress(base64.b64decode(encoded, validate=True), len(raw) + 1)
    except zlib.error as exc:
        raise ValueError("Invalid Saved match log") from exc
    if log != raw or not decoder.eof or decoder.unused_data:
        raise ValueError("Saved match log differs from deterministic replay")
    return encoded


def _completed_editions(tour, cp, life):
    results = []
    summaries = []
    for authority in tour.editions:
        result = completed_canonical_result(authority, cp.events, owner=life.branch_id)
        if not result:
            raise ValueError("A canonical opening Draw did not complete")
        confirmed = authority.model_copy(
            update={
                "tournament_fingerprint": result.fingerprint,
                "result_confirmed": True,
            }
        )
        awards = edition_results(confirmed, result)
        results.extend(awards)
        summaries.append(
            {
                "event_id": result.tournament_id,
                "winner": result.winner_player_id,
                "matches": len(result.matches),
                "awards": len(awards),
                "result_fingerprint": result.fingerprint,
                "stages": [a.model_dump(mode="json") for a in result.ranking_awards],
            }
        )
    return results, summaries


def _opening_records(cp, replay, life, w1, w2, summaries):
    records = [
        {
            "schema_version": "fax_opening_slot.v1",
            "record_id": f"slot-{slot.number}",
            "number": slot.number,
            "snapshot": slot.snapshot_fingerprint,
            "matches_zlib_base64": _match_log(slot, replay),
        }
        for slot in cp.events
    ]
    records.append(
        {
            "schema_version": "fax_opening_publication.v1",
            "record_id": "official-w2",
            "week_one": w1.model_dump(mode="json"),
            "opening_finals_race": _initial_race(life, w1).model_dump(mode="json"),
            "official": w2.model_dump(mode="json"),
            "editions": summaries,
        }
    )
    return records


def play_opening(revision, packages, world, life, *, replay=None):
    health = load_saved_health(
        revision.payload, run_id=life.run_id, branch_id=life.branch_id
    )
    if (
        not health
        or len(health) != 1
        or health[0].source_initial_world_fingerprint != world.fingerprint
    ):
        raise ValueError("Save the native opening health baseline before play")
    tour, publication = _tour(revision, packages, world, life)
    cp = _play(tour, world, life, health[0], revision.revision_id)
    results, summaries = _completed_editions(tour, cp, life)
    w1, w2 = _publish(life, publication, results)
    records = _opening_records(cp, replay, life, w1, w2, summaries)
    return (
        document(
            RESULTS,
            records,
            {
                "parent": revision.revision_id,
                "parent_hash": revision.content_hash,
                "terminal": cp.fingerprint,
                "publication": publication.fingerprint,
                "official": w2.fingerprint,
            },
            scope="opening_competition",
        ),
        summaries,
        w2,
    )
