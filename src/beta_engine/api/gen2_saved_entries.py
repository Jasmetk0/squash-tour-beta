"""Allow-listed public Entry facts from one already authenticated Saved Tour probe."""

from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult
from beta_engine.experiment_gen2 import native_entry_portfolio, native_qmain
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text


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


def _publication_receipt(probe, position):
    week, slot = position
    command = native_entry_portfolio.key(week, "decide", slot)
    result = native_entry_portfolio._entry(probe, probe.native_qmain, command)
    if ((result.get("stage"), result.get("week"), result.get("ordinal")) != ("decide", week, slot)
            or not isinstance(result.get("portfolio_result"), dict)):
        raise G2IntegrityError("Published Entry slot does not match the Saved Edition position")
    return result


def _applicants(result, edition):
    portfolio = EntryPortfolioResult.model_validate_json(u_text(result["portfolio_result"]))
    return [{"player_id": app.player_id, "origin": app.origin, "status": app.status}
            for app in portfolio.applications if app.edition_id == edition.edition_id and app.status != "withdrawn"]


def published_entries(probe, edition_id=None):
    """Read each Edition from its own last published slot in the selected revision."""
    latest = native_entry_portfolio.public_inspection(probe)
    if not latest or latest["saved_slot"] is None:
        return [], None
    visible, verified = [], set()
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
            if position not in verified:
                _publication_receipt(probe, position)
                verified.add(position)
            visible.append({"edition_id": owned.edition_id, "name": owned.name, **publication})
        elif owned.edition_id == edition_id:
            return _applicants(_publication_receipt(probe, position), owned), publication
    return visible, None
