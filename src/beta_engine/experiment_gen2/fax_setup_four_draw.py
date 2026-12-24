"""Verify what the stock four-Edition Draw proposal is allowed to freeze."""

from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.application.fax_opening_history import following_plan, opening_events
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import resolve_entry_timing
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.prestart_participation import (
    PARTICIPATION,
    PrestartParticipation,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
)
from beta_engine.experiment_gen2.fax_setup_prestart import (
    _FOLLOWING_FINGERPRINT,
    _FOUR_IDS,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

_OPENING = "fax_opening_draw.v1"
_FOLLOWING = "fax_following_field.v1"
_COMMON = {
    "event_id",
    "draw_week",
    "field",
    "wild_cards",
    "schema_version",
    "record_id",
}


def review_four_draw_document(proposal, clock):
    """Check exact scopes/dates. Future fields cannot contain preassigned Draws."""
    packages, document = proposal.packages, proposal.document
    following = following_plan(packages)
    if (
        canonical_hash(following) != _FOLLOWING_FINGERPRINT
        or document.package_id != DRAWS
    ):
        raise G2IntegrityError(
            "Four-Edition Draw requires the exact reviewed FOLLOWING source"
        )
    owner = packages.run_id, packages.branch_id
    dates = {}
    for event, _, timing in opening_events(
        packages, entry_position(clock, 0), following=following
    ):
        play = entry_position(clock, event.start_season_week - 1)
        dates[event.event_id] = resolve_entry_timing(timing, play)
    if tuple(dates) != _FOUR_IDS:
        raise G2IntegrityError(
            "Four-Edition Draw requires the exact four reviewed Edition timings"
        )
    records, nominations = {}, {}
    for row in document.entities:
        body = row.payload
        eid = body.get("event_id")
        if (
            eid not in dates
            or row.source_entity_id != body.get("record_id")
            or row.entity_kind != body.get("schema_version")
        ):
            raise G2IntegrityError("Four-Edition Draw contains foreign source scope")
        if row.entity_kind == PARTICIPATION:
            action = PrestartParticipation.model_validate_json(u_text(body))
            if (
                (action.run_id, action.branch_id) != owner
                or action.action != "definitive_wc"
                or action.effective != dates[eid]["qualification_close"]
            ):
                raise G2IntegrityError("Four-Edition Draw contains foreign WC evidence")
            selected = nominations.setdefault(eid, set())
            if action.player_id in selected:
                raise G2IntegrityError("Four-Edition Draw repeats WC evidence")
            selected.add(action.player_id)
            continue
        opening = eid in _FOUR_IDS[:2]
        kind, prefix = (_OPENING, "draw-") if opening else (_FOLLOWING, "field-")
        fields = _COMMON | ({"draw_input", "draw"} if opening else {"seed"})
        if (
            row.entity_kind != kind
            or row.source_entity_id != prefix + eid
            or set(body) != fields
            or eid in records
            or body["draw_week"] != dates[eid]["draw"].model_dump(mode="json")
        ):
            raise G2IntegrityError(
                "Four-Edition Draw differs from its reviewed assigned/unassigned scope"
            )
        field = TournamentEntryField.model_validate_json(u_text(body["field"]))
        cards = TournamentWildCardAuthority.model_validate_json(
            u_text(body["wild_cards"])
        )
        if (
            (field.run_id, field.branch_id, field.event_id) != (*owner, eid)
            or (cards.run_id, cards.branch_id, cards.event_id) != (*owner, eid)
            or cards.entry_field_fingerprint != field.fingerprint
            or len(cards.active_wild_card_player_ids) != field.capacity.wild_card_slots
        ):
            raise G2IntegrityError(
                "Four-Edition Draw needs its full owned field and WC evidence"
            )
        records[eid] = set(cards.active_wild_card_player_ids)
    if set(records) != set(_FOUR_IDS) or (
        {eid: nominations.get(eid, set()) for eid in records} != records
    ):
        raise G2IntegrityError(
            "Four-Edition Draw has incomplete Edition or WC source evidence"
        )
    return {
        "following_plan_fingerprint": _FOLLOWING_FINGERPRINT,
        "materialized_draw_edition_ids": list(_FOUR_IDS[:2]),
        "unassigned_following_field_edition_ids": list(_FOUR_IDS[2:]),
    }
