"""V6 opt-in rehearsal for the two concurrent W61 obligations.

This is a read-only check over an already verified projection. It registers
no command, writes no receipts and grants no live adoption authority. V5's
existing Finals command owns the Finals half exactly once.
"""

from dataclasses import dataclass
from types import SimpleNamespace

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_draw import draw_from_field
from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.application.fax_second_season import SecondSeason
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.opening_main import regular_command, regular_receipt
from beta_engine.experiment_gen2 import fax_finals_entry as finals
from beta_engine.experiment_gen2 import fax_finals_race
from beta_engine.experiment_gen2 import fax_regular_entry as regular
from beta_engine.experiment_gen2.fax_regular_draw import _current_players, _notice, _qualified
from beta_engine.experiment_gen2.fax_second_preview import boundary_work, reviewed_calendar
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


@dataclass(frozen=True, slots=True)
class BoundaryReview:
    missing_entries: tuple[str, ...]
    missing_draws: tuple[str, ...]
    checked_draws: tuple[tuple[str, str], ...]


def _snapshot(rt):
    rt._check_head()
    state = rt.signed
    if (rt.pending or rt.state != state or state.slot_cursor or rt.pointer_id != rt.branch_id
            or (state.run_id, state.branch_id) != (rt.run_id, rt.branch_id)):
        raise ValueError("Require the original Branch at a clean Saved boundary")
    week = state.week
    if ((week.season_index, week.week) != (0, 61) or week != rt.cp.week
            or week.calendar != rt.clock or not state.opening_finals_race):
        raise ValueError("V6 overlap is specific to the first FAX W61 before play")
    return rt.head_id, rt.head_root


def _sources(rt, review):
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    root = rt.saved.competition_root
    if root.schema_version != "fax_sporting_root.v1" or not packages or root.package_fingerprint != packages.fingerprint:
        raise G2IntegrityError("W61 package state differs from its owned sporting root")
    first = CalendarPackageRunAdapter.project_calendar(packages, package_id=CALENDAR)
    second = reviewed_calendar(review, packages)
    events = {e.event_id: e for projection in (first, second) for e in projection.calendar.events}
    entities = {
        e.source_entity_id: (e, events[e.source_entity_id]) for e in packages.entities
        if e.source_package_id in (first.package_id, second.package_id) and e.source_entity_id in events
    }
    return packages, first, second, entities


def _check_regular(rt, row, review, packages, entities, due):
    life, _ = rt._native_inputs()
    if ((life.run_id, life.branch_id, life.week) != (rt.run_id, rt.branch_id, rt.signed.week)
            or life.fingerprint != rt.signed.lifecycle_fingerprint):
        raise G2IntegrityError("Wrong W61 lifecycle")
    command = SimpleNamespace(command_id=regular_command(life.week))
    expected = regular._resolve_week(rt, command, life, (packages, entities, review.entries), due)
    if canonical_hash(row.result["entry"]) != canonical_hash(expected):
        raise G2IntegrityError("Incomplete or changed W61 regular nominations")


def _check_finals(rt, row, first):
    calendar, plan, transition, _ = finals.publication(rt)
    frozen = fax_finals_race.qualification(rt, finals.COMMAND)
    config, race, _, selected = frozen
    publication = canonical_hash(transition.model_dump(mode="json"))
    if (calendar.fingerprint != first.fingerprint or config.calendar_content_fingerprint != first.content_fingerprint
            or config.cutoff_transition_fingerprint != publication
            or (config.run_id, config.branch_id) != (rt.run_id, rt.branch_id)):
        raise G2IntegrityError("Foreign W61 Finals evidence")
    component = finals.capture(frozen, rt.world.bootstrap_seed, plan)
    expected = {
        "schema_version": "fax_finals_week.v1", "week": rt.signed.week.model_dump(mode="json"),
        "draws": [FINALS_ID], "publication": publication, "race": race.fingerprint,
        "selection": selected.fingerprint, "component": component,
    }
    if canonical_hash(row.result["entry"]) != canonical_hash(expected):
        raise G2IntegrityError("Incomplete or changed W61 Finals nominations")
    inputs, = component["draw_inputs"]
    draws, = component["draw_authorities"]
    return (TournamentDrawInputAuthority.model_validate_json(inputs["payload_json"]),
            TournamentDrawAuthority.model_validate_json(draws["payload_json"]))


def _opening_draw(rt, review, eid, packages, entities):
    dates, = [p for p in review.entries if p.event_id == eid and p.draw == rt.signed.week]
    _notice(rt, packages, entities[eid][0], dates)
    authority, field, wc, _ = _qualified(rt, packages, entities, review.entries, dates)
    seed = int(canonical_hash([rt.world.bootstrap_seed, eid, "draw"])[:12], 16)
    return draw_from_field(authority, field, wc, seed)


def _check_draw(authority, source, calendar, event, play):
    inputs, draw = source
    binding = authority.canonical_binding
    if (authority.edition.week != play or binding is None or binding.calendar != play.calendar
            or binding.source_event != event or binding.calendar_projection_fingerprint != calendar.fingerprint
            or binding.run_package_state_fingerprint != calendar.run_package_state_fingerprint):
        raise G2IntegrityError("W61 Draw has a foreign Calendar, Edition or package")
    if binding.draw_input != inputs or authority.draw != draw:
        raise G2IntegrityError("W61 Draw differs from the original nominations")
    return draw.fingerprint


def _draws(rt, targets):
    rows = {}
    for authority in rt.signed.editions:
        eid = authority.edition.edition_id
        if eid in targets:
            if eid in rows:
                raise G2IntegrityError("Duplicate W61 Draw")
            rows[eid] = authority
        elif authority.edition.week.ordinal in (60, 61):
            raise G2IntegrityError("Unexpected Edition in the W61 Draw window")
    return rows


def _inspect(rt, review):
    packages, first, second, entities = _sources(rt, review)
    week = rt.signed.week
    due = boundary_work(review, week)["operations"]
    opening = {p.event_id: p.play for p in review.entries if p.draw == week}
    if tuple(sorted(opening)) != due["draw"] or len(opening) != 2:
        raise G2IntegrityError("Expected both S2 opening Draws")
    targets = {FINALS_ID: week, **opening}
    rows = _draws(rt, targets)
    missing = []
    ordinary = regular_receipt(rt.signed, week)
    final = finals.receipt(rt.signed)
    if ordinary is None:
        missing.append(regular_command(week))
    else:
        _check_regular(rt, ordinary, review, packages, entities, due)
    if final is None:
        missing.append(finals.COMMAND)
    else:
        final_draw = _check_finals(rt, final, first)
    if missing:
        if rows:
            raise G2IntegrityError("W61 Draw recorded before both nominations")
        return BoundaryReview(tuple(missing), tuple(targets), ())

    checked = []
    for eid, play in targets.items():
        is_final = eid == FINALS_ID
        source = final_draw if is_final else _opening_draw(rt, review, eid, packages, entities)
        _current_players(rt, source[0])
        if eid in rows:
            digest = _check_draw(rows[eid], source, first if is_final else second, entities[eid][1], play)
            checked.append((eid, digest))
    return BoundaryReview((), tuple(eid for eid in targets if eid not in rows), tuple(checked))


def inspect_w61(rt, review: SecondSeason) -> BoundaryReview:
    """Rebuild from the current signed inputs. Never carry trust across reads."""
    before = _snapshot(rt)
    result = _inspect(rt, review)
    if _snapshot(rt) != before:
        raise G2IntegrityError("Saved head changed while checking W61")
    return result


def require_w61_complete(rt, review: SecondSeason) -> BoundaryReview:
    result = inspect_w61(rt, review)
    if result.missing_entries:
        raise ValueError(f"Missing W61 nominations {result.missing_entries}")
    if result.missing_draws:
        raise ValueError(f"Missing W61 Draws {result.missing_draws}")
    return result
