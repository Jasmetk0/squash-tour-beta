"""Allow-listed public Entry facts from one already authenticated Saved Tour probe."""

from beta_engine.experiment_gen2 import entry_evidence, native_entry_portfolio, native_qmain
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _edition_position(edition, completed):
    """Last slot actually applicable to the Edition, at or before the global boundary."""
    week, slot = completed
    dates = edition.dates()
    local_slot = edition.decision_slots_per_week
    candidates = []
    for window in ("main", "qualification"):
        upper = min(week, dates[f"{window}_close"].ordinal)
        if upper >= dates[f"{window}_open"].ordinal:
            candidates.append((upper, min(slot, local_slot) if upper == week else local_slot))
    return max(candidates, default=None)


def _check_publication(result, position):
    week, slot = position
    if (result is None
            or (result.get("stage"), result.get("week"), result.get("ordinal")) != ("decide", week, slot)
            or not isinstance(result.get("portfolio_result"), dict)):
        raise G2IntegrityError("Published Entry slot does not match the Saved Edition position")


def _publication_receipt(probe, position, inspection):
    week, slot = position
    command = native_entry_portfolio.key(week, "decide", slot)
    # Receipt data itself can claim the wrong position. Reuse by the actual
    # authenticated command key selected for this probe, never those claims.
    known = command == inspection.command
    result = inspection.result if known else native_entry_portfolio._entry(
        probe, probe.native_qmain, command, portfolio_fingerprint=inspection.portfolio_fingerprint,
    )
    _check_publication(result, position)
    return result, inspection.parsed if known else None


def _check_publications(probe, positions, inspection):
    """Each of these Saved decisions must exist and claim its own position."""
    commands = {native_entry_portfolio.key(week, "decide", slot): (week, slot) for week, slot in positions}
    if inspection.command in commands:
        _check_publication(inspection.result, commands.pop(inspection.command))
    for command, result in native_entry_portfolio._saved_entries(
            probe, probe.native_qmain, tuple(commands), inspection.portfolio_fingerprint):
        _check_publication(result, commands.pop(command))
    if commands:
        raise G2IntegrityError("Published Entry slot has no exact Saved history")


def _applicants(probe, result, edition, *, parsed):
    portfolio = parsed if parsed is not None else entry_evidence.read_result(probe, result)
    return [{"player_id": app.player_id, "origin": app.origin, "status": app.status}
            for app in portfolio.applications if app.edition_id == edition.edition_id and app.status != "withdrawn"]


def published_entries(probe, edition_id=None):
    """Read each Edition from its own last published slot in the selected revision."""
    inspection = native_entry_portfolio.inspect_saved_entries(probe, include_applications=False)
    if inspection is None or inspection.public["saved_slot"] is None:
        return [], None
    latest = inspection.public
    visible, positions = [], {}
    for row in latest["edition_lists"]:
        owned = native_qmain.owned_edition(probe.native_qmain, row["edition_id"])
        if not isinstance(owned, native_entry_portfolio.PortfolioEdition):
            continue
        position = _edition_position(owned, latest["saved_slot"])
        if position is None:
            continue  # An announced Edition without a completed own slot is not a published empty list.
        ordinal, slot = position
        calendar = probe.clock.position_at_ordinal(ordinal)
        publication = {
            "season_index": calendar.season_index, "week": calendar.season_week, "slot": slot,
            "draw_outcome": row["draw_outcome"],
        }
        if edition_id is None:
            # Even a displayed empty Edition list must be backed by that exact Saved command.
            positions[position] = None
            visible.append({"edition_id": owned.edition_id, "name": owned.name, **publication})
        elif owned.edition_id == edition_id:
            result, parsed = _publication_receipt(probe, position, inspection)
            return _applicants(probe, result, owned, parsed=parsed), publication
    _check_publications(probe, positions, inspection)
    return visible, None
