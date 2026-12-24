"""An announced Edition whose Main closes on or after the first Run week.

The archived action sees the notice and its window. Only the live Tour can
supply the Official snapshot. These dates are never a PrestartBinding.
"""

from typing import Literal

from pydantic import Field

from beta_engine.domain.calendar.prestart_week import PrestartWeek, entry_position
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at
from beta_engine.domain.tournaments.prestart_entry import PublicAnnouncement


class OpeningMainTiming(FrozenInput):
    """The two-week Main and one-week Qualification with no publication override."""

    schema_version: Literal["opening_main_timing.v1"] = "opening_main_timing.v1"
    announcement: PrestartWeek
    main_open: PrestartWeek | RunWeekPosition
    draw: RunWeekPosition

    def resolve(self, play: RunWeekPosition) -> dict:
        return _resolve_opening(self, play, 2, 1)


class VariableOpeningMainTiming(FrozenInput):
    """Explicit window lengths for a reviewed Edition. V1 keeps its exact wire form."""

    schema_version: Literal["opening_main_timing.v2", "opening_main_timing.v3"]
    announcement: PrestartWeek
    main_open: PrestartWeek | RunWeekPosition
    draw: RunWeekPosition
    main_duration_weeks: int = Field(ge=1)
    qualification_duration_weeks: int = Field(ge=1)

    def resolve(self, play: RunWeekPosition) -> dict:
        dates = _resolve_opening(self, play, self.main_duration_weeks, self.qualification_duration_weeks)
        if self.schema_version == "opening_main_timing.v3":
            # Only a deliberate selection of the initial Official snapshot.
            # Nothing in this notice supplies ranking rows or an earlier completed Run week.
            if self.main_open.ordinal >= 0 or dates["main_close"].ordinal != 0:
                raise ValueError("OPENING_INITIAL_PUBLICATION_SCOPE")
            dates["default_ranking_completed_week"] = None
            dates["ranking_source"] = "explicit_publication_override"
        return dates


def _resolve_opening(timing, play, main_weeks, qualification_weeks):
    if not isinstance(play, RunWeekPosition) or any(
        p.calendar != play.calendar for p in (timing.announcement, timing.main_open, timing.draw)
    ):
        raise ValueError("Opening Entry must use one Run calendar")
    start = timing.main_open.ordinal
    if start < timing.announcement.ordinal + 1:
        raise ValueError("Opening Main requires one full week of public notice")
    close = start + main_weeks - 1
    if close < 0:
        raise ValueError("Use historical Entry for a prestart publication")
    q_close = close + qualification_weeks
    if not q_close < timing.draw.ordinal < play.ordinal:
        raise ValueError("Opening Draw must follow Qualification and precede play")
    publication = entry_position(play.calendar, close)
    commitment = entry_position(play.calendar, q_close)
    return {
        "announcement": timing.announcement,
        "main_open": timing.main_open,
        "main_close": publication,
        "qualification_open": entry_position(play.calendar, close + 1),
        "qualification_close": commitment,
        "final_commitment": commitment,
        "draw": timing.draw,
        "default_ranking_completed_week": entry_position(play.calendar, close - 1),
        "ranking_publication_week": publication,
        "ranking_source": "after_main_closing_minus_one",
    }


class AnnouncedOpeningMain(FrozenInput):
    timing: OpeningMainTiming | VariableOpeningMainTiming
    announcement: PublicAnnouncement

    def verify(self, *, run_id, branch_id, event_id, version, play):
        self.timing.resolve(play)
        notice = self.announcement
        if (
            (notice.run_id, notice.branch_id, notice.event_id) != (run_id, branch_id, event_id)
            or notice.edition_version != version
            or notice.timing_fingerprint != canonical_hash(self.timing.model_dump(mode="json"))
            or notice.effective != self.timing.announcement
        ):
            raise ValueError("Opening notice differs from the exact Edition or schedule")
        return self

    def public_at(self, current: PrestartWeek, *, play: RunWeekPosition):
        if not isinstance(current, PrestartWeek) or current.calendar != play.calendar:
            raise ValueError("Archived Main accepts only historical dates on this clock")
        dates = self.timing.resolve(play)
        if current.ordinal < self.announcement.effective.ordinal:
            return None
        return {
            "event_id": self.announcement.event_id,
            "window": entry_window_at(dates, current),
            "ranking": None,
        }


def _confirmed_entry(receipt, scope):
    """Match the bulletin to the one accepted live operation, including its confirmation."""
    command = receipt.request.get("command")
    if not isinstance(command, dict) or receipt.request.get("explicit_confirmation") is not True:
        raise ValueError("Missing confirmed live FAX Entry")
    expected = ("resolve-live-entry", receipt.command_id)
    if (command.get("action"), command.get("command_id")) != expected or command.get("data") != scope:
        raise ValueError("Foreign FAX Entry command")
    result = receipt.result
    if (result.get("action"), result.get("command_id")) != expected or not receipt.command_id:
        raise ValueError("Foreign FAX Entry result")
    entry = result.get("entry")
    if not isinstance(entry, dict):
        raise ValueError("Missing FAX Entry bulletin")
    return entry


def _require_opening_publication(first, event, entry):
    try:
        _confirmed_entry(first, {"scope": "fax-opening-week.v1"})
    except ValueError as exc:
        raise ValueError("Invalid opening public event") from exc
    if (
        event["kind"] != "opening_edition_announced"
        or event["week"] != entry["week"]
        or (event["week"]["season_index"], event["week"]["week"]) != (0, 1)
    ):
        raise ValueError("Invalid opening public event")


def opening_publication(state):
    """Allow only public fields from the authenticated W1 opening event.

    Callers provide a verified Tour, never an Admin request or the Calendar.
    No unconfirmed command, candidate choice or ranking authority is public.
    """
    receipts = getattr(state, "receipts", ())
    if not receipts:
        return None
    first = receipts[0]
    entry = first.result.get("entry")
    if not isinstance(entry, dict) or entry.get("schema_version") != "fax_opening_week.v1":
        return None
    event = entry["opening_public_event"]
    _require_opening_publication(first, event, entry)
    return {key: event[key] for key in (
        "kind", "week", "announced_edition_ids", "name", "host_country",
        "category", "play_week", "main_open",
    )}


def second_week_receipt(state):
    """Authenticate the simultaneous W2 operation from the verified Tour."""
    if getattr(state, "opening_finals_race", None) is None:
        return None
    completed = [
        r for r in state.receipts
        if r.result.get("entry", {}).get("schema_version") == "fax_second_week.v1"
    ]
    if not completed:
        return None
    receipt, = completed
    entry = _confirmed_entry(receipt, {"scope": "fax-second-week.v1"})
    if entry["week"] != entry_position(state.week.calendar, 1).model_dump(mode="json"):
        raise ValueError("Invalid live opening bulletin")
    return receipt


def _latest_bulletin(state, target):
    if target.season_index == 0 and target.ordinal >= 3 and getattr(state, "opening_finals_race", None):
        completed = entry_position(target.calendar, target.ordinal - 1)
        receipt = regular_receipt(state, completed)
        if receipt is not None:
            return receipt
    return second_week_receipt(state) if target.ordinal >= 2 else None


def public_opening_notices(state, target):
    """Only notices known before the transition, including previous public hosts."""
    receipt = _latest_bulletin(state, target)
    if receipt is not None:
        entry = receipt.result["entry"]
        return (*entry["prior_notices"], *entry["announcements"])
    opening = opening_publication(state)
    if opening and target.ordinal > 0:
        return (*state.receipts[0].result["entry"]["preannounced_hosts"], opening)
    return ()


REGULAR_SCOPE = {"scope": "fax-regular-week.v1"}


def regular_command(week):
    # Keep every historical v5 identity. The next season has its own receipts.
    prefix = f"s{week.season_index + 1}-" if week.season_index else ""
    return f"fax-regular-entry-{prefix}w{week.week}"


def regular_receipt(state, week):
    """Select the receipt for this exact week in a verified Tour projection."""
    if getattr(state, "opening_finals_race", None) is None:
        return None
    command_id = regular_command(week)
    matches = [r for r in state.receipts if r.command_id == command_id]
    if not matches:
        return None
    receipt, = matches
    entry = _confirmed_entry(receipt, REGULAR_SCOPE)
    if entry.get("schema_version") != "fax_regular_week.v1" or entry.get("week") != week.model_dump(mode="json"):
        raise ValueError("Invalid FAX regular receipt")
    return receipt
