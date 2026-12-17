"""Build the due Draw from authenticated qualification, never from today's ranking."""

import json

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_draw import draw_from_field
from beta_engine.application.fax_opening_history import CALENDAR, confirmed_opening_mains
from beta_engine.application.fax_opening_week import restore_main_cuts
from beta_engine.application.native_entry_validation import require_active_professional
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.fax_live_qualification import LiveFaxQualification
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.prestart_entry import edition_version
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority
from beta_engine.experiment_gen2.fax_regular_sources import (
    batch_from, mains_from, previous, restore_cuts, sources,
)
from beta_engine.experiment_gen2.fax_week_two import close_pair, historical_mains
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _announced_edition(entry, dates):
    if dates.announcement.ordinal == 0:
        item = entry["opening_public_event"]
        if item["announced_edition_ids"] != [dates.event_id]:
            raise G2IntegrityError("Wrong W1 announcement")
        return item, entry["announcement_edition_version"]
    matches = [a for a in entry["announcements"] if a["event_id"] == dates.event_id]
    if len(matches) != 1:
        raise G2IntegrityError("Missing or repeated FAX announcement")
    return matches[0], matches[0]["edition_version"]


def _notice(rt, packages, entity, dates):
    if isinstance(dates.announcement, PrestartWeek):
        binding, play = confirmed_opening_mains(packages, rt.clock)[dates.event_id]
        if play != dates.play or binding.announcement.effective != dates.announcement:
            raise G2IntegrityError("Foreign prestart announcement")
        return binding.announcement.fingerprint
    entry = previous(rt, dates.announcement).result["entry"]
    item, version = _announced_edition(entry, dates)
    if (version != edition_version(entity) or item["week"] != dates.announcement.model_dump(mode="json")
            or item["play_week"] != dates.play.model_dump(mode="json")
            or item["main_open"] != dates.main_open.model_dump(mode="json")
            or item["host_country"] != entity.payload["host_country"]):
        raise G2IntegrityError("Wrong live FAX announcement or Edition version")
    return canonical_hash(item)


def _main(rt, packages, dates, ids, life):
    closing = previous(rt, dates.main_close)
    if isinstance(dates.main_open, PrestartWeek):
        opening = closing.result["entry"]
        mains, _ = historical_mains(rt, opening, packages, life)
        signed = rt.signed.model_copy(update={
            "receipts": (closing,), "rankings": (rt.ranking_at(dates.main_close.ordinal),),
        })
        return mains, restore_main_cuts(signed)
    mains = mains_from(life, previous(rt, dates.main_open), ids)
    return mains, restore_cuts(rt, dates.main_close, closing, mains)


def _qualified(rt, packages, entities, plans, dates):
    week = dates.qualification
    ids = tuple(p.event_id for p in plans if p.qualification == week)
    receipt = previous(rt, week)
    entry = receipt.result["entry"]
    life, _ = rt.history_at(week.ordinal)
    batch = batch_from(receipt, week, rt.run_id, rt.branch_id)
    mains, cuts = _main(rt, packages, dates, ids, life)
    rebuilt = close_pair(cuts, mains, batch, life, entities)
    if entry["fields"] != rebuilt or tuple(cuts) != ids:
        raise G2IntegrityError("Stored qualification differs from the original decisions or cut")
    row = rebuilt[dates.event_id]
    field = TournamentEntryField.model_validate_json(json.dumps(row["field"]))
    wc = TournamentWildCardAuthority.model_validate_json(json.dumps(row["wild_cards"]))
    return cuts[dates.event_id], field, wc, canonical_hash(receipt.model_dump(mode="json"))


def _current_players(rt, inputs):
    life, _ = rt._native_inputs()
    players = {p.player_id: p for p in life.players}
    for group in (inputs.direct_main_player_ids, inputs.qualification_player_ids, inputs.wild_card_player_ids):
        for pid in group:
            require_active_professional(life, players, pid)


def saved_source(rt, eid):
    packages, entities, plans = sources(rt)
    dates, = [p for p in plans if p.event_id == eid and p.draw == rt.signed.week]
    entity, event = entities[eid]
    calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id=CALENDAR)
    if [e for e in calendar.calendar.events if e.event_id == eid] != [event]:
        raise G2IntegrityError("Live Draw differs from copied FAX Calendar")
    notice = _notice(rt, packages, entity, dates)
    authority, field, wc, digest = _qualified(rt, packages, entities, plans, dates)
    seed = int(canonical_hash([rt.world.bootstrap_seed, eid, "draw"])[:12], 16)
    inputs, draw = draw_from_field(authority, field, wc, seed)
    _current_players(rt, inputs)
    proof = LiveFaxQualification(
        announcement=dates.announcement, opening=dates.main_open, closing=dates.main_close,
        qualification=dates.qualification, draw=dates.draw, play=dates.play,
        notice_fingerprint=notice, qualification_receipt=digest, field_fingerprint=field.fingerprint,
        authority_fingerprint=authority.fingerprint, official_fingerprint=authority.ranking_snapshot_fingerprint,
        event_fingerprint=canonical_hash(event.model_dump(mode="json")), package_fingerprint=packages.fingerprint,
    )
    return FaxReferencePlayerDraw(
        run_package_state_fingerprint=packages.fingerprint,
        calendar_projection_fingerprint=calendar.fingerprint,
        source_event=event, draw_input=inputs, draw=draw, live_qualification=proof,
    )
