"""Resolve prestart eligibility from the exact Saved Draw source, including replay."""

from beta_engine.domain.tournaments.prestart_entry import confirmed_binding
from beta_engine.domain.tournaments.prestart_participation import require_prestart_draw
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


def verify_saved_participation(payload, authority, lifecycle, *, tour=None, opening_receipt=None):
    packages = load_saved_run_package_state(
        payload, run_id=lifecycle.run_id, branch_id=lifecycle.branch_id
    )
    if packages is None:
        raise ValueError("Missing Saved historical Entry sources")
    play = authority.edition.week
    draw = authority.canonical_binding.draw_input
    matches = [
        e
        for e in packages.entities
        if e.source_entity_id == draw.event_id and e.entity_kind == "calendar.event.v1"
    ]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous Saved Edition")
    if authority.canonical_binding.live_qualification is not None:
        _verify_crossing_entry(packages, authority, lifecycle, opening_receipt)
        return
    binding = confirmed_binding(packages, matches[0], play)
    if binding.fingerprint != draw.tournament_ranking_authority_fingerprint:
        raise ValueError("Draw source differs from historical participation authority")
    from beta_engine.application.fax_opening_history import EIGHT_MAIN, ELEVEN_NOTICE, FIRST_LIVE, following_plan

    if draw.event_id == FIRST_LIVE and following_plan(packages) in (EIGHT_MAIN, ELEVEN_NOTICE):
        _verify_live_draw(authority, lifecycle, tour, binding, opening_receipt)
        return
    require_prestart_draw(packages, lifecycle, binding, play, draw)


def _verify_crossing_entry(packages, authority, lifecycle, receipt):
    from beta_engine.application.fax_opening_history import confirmed_opening_mains
    from beta_engine.domain.run_packages import canonical_hash

    binding = authority.canonical_binding
    proof = binding.live_qualification
    source, play = confirmed_opening_mains(packages, lifecycle.week.calendar)[binding.draw_input.event_id]
    if (
        receipt is None or canonical_hash(receipt.model_dump(mode="json")) != proof.qualification_receipt
        or source.announcement.fingerprint != proof.notice_fingerprint
        or source.announcement.effective != proof.verify(binding)
        or proof.draw != lifecycle.week or proof.play != play
        or packages.fingerprint != proof.package_fingerprint
    ):
        raise ValueError("Live qualification requires its actual prestart notice and signed decisions")
    _require_available_draw_players(lifecycle, binding.draw_input)


def _verify_live_draw(authority, lifecycle, tour, binding, opening_receipt):
    draw = authority.canonical_binding.draw_input
    from beta_engine.application.fax_live_entry_draw import live_draw_at_cutoff

    # The W1 replay already checked the complete slot against the original
    # Main ledger and the live v87 roster. The current roster was checked
    # again by require_professional_saved_draw at actual adoption.
    if tour is None:
        raise ValueError("Missing Tour position for the live Qualification receipt")
    if opening_receipt is None:
        if not tour.receipts:
            raise ValueError("Missing earlier live Qualification receipt")
        opening_receipt = tour.receipts[0]
    _require_available_draw_players(lifecycle, draw)
    expected = live_draw_at_cutoff(
        opening_receipt.model_dump(mode="json"), binding=binding,
        week=tour.week, slot_cursor=tour.slot_cursor,
    )
    if (draw, authority.draw) != expected:
        raise ValueError("Saved Draw differs from the earlier live Qualification")


def _require_available_draw_players(lifecycle, draw):
    """Retirement does not erase the earlier Tour entry date."""
    from beta_engine.application.native_entry_validation import require_active_professional

    players = {p.player_id: p for p in lifecycle.players}
    for group in (
        draw.direct_main_player_ids,
        draw.qualification_player_ids,
        draw.wild_card_player_ids,
    ):
        for pid in group:
            require_active_professional(lifecycle, players, pid)


def _saved_history(repository, run_id, branch_id):
    from beta_engine.infrastructure.db.player_lifecycle_state import (
        load_saved_lifecycle,
    )

    state = repository.get_branch_revision_state(branch_id=branch_id)
    revision = state.saved_revision
    if state.run_id != run_id or revision.branch_id != branch_id:
        raise ValueError("Historical eligibility requires a Branch-owned Saved head")
    scope = {"run_id": run_id, "branch_id": branch_id}
    packages = load_saved_run_package_state(revision.payload, **scope)
    lives = load_saved_lifecycle(revision.payload, **scope)
    if not packages or not lives or not lives[0].policy.requires_turn_pro:
        raise ValueError("Missing native Saved v87 player history")
    lifecycle = lives[0]
    return state, scope, packages, lifecycle


def _saved_binding(packages, package_id, event_id, lifecycle):
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    matches = [
        e
        for e in packages.entities
        if e.source_entity_id == event_id and e.entity_kind == "calendar.event.v1"
    ]
    if len(matches) != 1 or matches[0].source_package_id != package_id:
        raise ValueError("Missing or ambiguous Saved Edition")
    entity = matches[0]
    clock = lifecycle.week.calendar
    play = RunWeekPosition(
        calendar=clock,
        season_index=int(str(entity.payload["season"]).split("/")[0])
        - clock.start_year,
        week=entity.payload["start_season_week"],
    )
    return confirmed_binding(packages, entity, play), play


def inspect_saved_action(
    repository, *, run_id, branch_id, package_id, event_id, player_id, action
):
    from beta_engine.domain.players.prestart_turn_pro import historical_professionals
    from beta_engine.domain.tournaments.prestart_participation import (
        participation_index,
    )

    state, scope, packages, lifecycle = _saved_history(repository, run_id, branch_id)
    binding, play = _saved_binding(packages, package_id, event_id, lifecycle)
    record = participation_index(packages).get((event_id, player_id, action))
    if not record:
        raise ValueError("Missing actual participation evidence")
    pro = historical_professionals(packages).get(player_id)
    record.verify(binding=binding, play=play, lifecycle=lifecycle, professional=pro)
    return {
        **scope,
        "revision_id": state.saved_head_revision_id,
        "event_id": event_id,
        "player_id": player_id,
        "action": action,
        "eligible": True,
        "action_fingerprint": record.fingerprint,
        "turn_pro_fingerprint": pro.fingerprint,
        "effective": record.effective.model_dump(mode="json"),
    }
