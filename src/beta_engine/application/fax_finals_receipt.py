"""One confirmation boundary for the live W61 selection and its Saved Draw."""

from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID


COMMAND = "fax-finals-entry-w61"
SCOPE = {"scope": "fax-finals-week.v1"}


def _confirmed_selection(row):
    # The Tour service imports the adoption reducer during its own setup.
    from beta_engine.application.calendar_tour_service import CalendarTourCommit

    if row.request.get("explicit_confirmation") is not True:
        raise ValueError("Finals selection requires explicit confirmation")
    command = CalendarTourCommit.model_validate(row.request).command
    if (command.action != "resolve-live-entry" or command.data != SCOPE
            or command.command_id != COMMAND or command.edition_id is not None
            or row.result.get("action") != command.action or row.result.get("command_id") != COMMAND):
        raise ValueError("Foreign W61 Finals command")
    return row.result.get("entry")


def receipt(state):
    """Return no result before Finals. Reject a malformed or repeated Saved selection."""
    if (state.week.season_index, state.week.week) != (0, 61):
        return None
    rows = [r for r in state.receipts if r.command_id == COMMAND]
    if not rows:
        return None
    if len(rows) != 1:
        raise ValueError("Repeated W61 Finals evidence")
    row = rows[0]
    entry = _confirmed_selection(row)
    if (not isinstance(entry, dict) or entry.get("schema_version") != "fax_finals_week.v1"
            or entry.get("draws") != [FINALS_ID] or entry.get("week") != state.week.model_dump(mode="json")):
        raise ValueError("Invalid W61 Finals evidence")
    return row
