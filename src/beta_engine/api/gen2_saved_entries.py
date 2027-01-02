"""Allow-listed public Entry facts from one already authenticated Saved Tour probe."""

from beta_engine.experiment_gen2 import (
    entry_evidence,
    native_entry_portfolio,
    native_qmain,
    saved_reader,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _edition_position(edition, completed):
    """Last slot actually applicable to the Edition, at or before the global boundary."""
    week, slot = completed
    dates = edition.dates()
    local_slot = edition.decision_slots_per_week
    candidates = []
    for window in ("main", "qualification"):
        upper = min(week, dates[f"{window}_close"].ordinal)
        # A pre-Run cut is authenticated by the opening package. It has no
        # live decision command or position on the Run calendar.
        if upper >= max(0, dates[f"{window}_open"].ordinal):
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


def _publications(probe, inspection):
    """``(Edition, position, public facts)`` of each inspected Edition with a published slot."""
    latest = inspection.public
    for row in latest["edition_lists"]:
        owned = native_qmain.owned_edition(probe.native_qmain, row["edition_id"])
        if not isinstance(owned, native_entry_portfolio.PortfolioEdition):
            continue
        position = _edition_position(owned, latest["saved_slot"])
        if position is None:
            continue  # An announced Edition without a completed own slot is not a published empty list.
        ordinal, slot = position
        calendar = probe.clock.position_at_ordinal(ordinal)
        yield owned, position, {
            "season_index": calendar.season_index, "week": calendar.season_week, "slot": slot,
            "draw_outcome": row["draw_outcome"],
        }


def _verified_editions(probe, inspection):
    published = list(_publications(probe, inspection))
    # Even a displayed empty Edition list must be backed by that exact Saved command.
    _check_publications(probe, dict.fromkeys(position for _, position, _ in published), inspection)
    return [{"edition_id": owned.edition_id, "name": owned.name, **publication}
            for owned, _, publication in published]


def published_entries(probe, edition_id=None, *, editions=None):
    """Read each Edition from its own last published slot in the selected revision.

    ``editions`` limits the proof of the Saved Draws to these Editions.
    """
    inspection = native_entry_portfolio.inspect_saved_entries(probe, include_applications=False, editions=editions)
    if inspection is None or inspection.public["saved_slot"] is None:
        return [], None
    if edition_id is None:
        return _verified_editions(probe, inspection), None
    for owned, position, publication in _publications(probe, inspection):
        if owned.edition_id == edition_id:
            result, parsed = _publication_receipt(probe, position, inspection)
            return _applicants(probe, result, owned, parsed=parsed), publication
    return [], None


def shown_entries(probe, edition_id):
    """``published_entries`` of one Edition, without proving the Draws of all the others.

    Reauthenticate its receipts on every page. The score-slot cache does not
    prove Entry publications and a matching Saved position is not a row proof.
    """
    specs = getattr(probe.native_qmain, "editions", ())
    return published_entries(probe, edition_id, editions=tuple(e for e in specs if e.edition_id == edition_id))


class ShownEditions:
    """The list of ``published_entries`` whose rows are read and proven only when a page shows them.

    The proof reads a complete Saved decision for every listed Edition, so the
    kept reader of this exact Saved position does it once for the same page.
    """

    def __init__(self, probe, *, reuse=True):
        self.probe = probe
        self.reuse = reuse
        self.editions = self._shown("listed-entry-editions", self._listed)

    def _shown(self, key, build):
        return saved_reader.shown(self.probe, key, build) if self.reuse else build()

    def _listed(self):
        probe = self.probe
        first = native_entry_portfolio.inspect_saved_entries(probe, include_applications=False, editions=())
        saved_slot = first.public["saved_slot"] if first is not None else None
        if saved_slot is None:
            return ()
        return tuple(
            spec for spec in probe.native_qmain.editions
            if isinstance(spec, native_entry_portfolio.PortfolioEdition)
            and native_entry_portfolio.is_public(probe, spec, opening_ids=first.opening_ids)
            and _edition_position(spec, saved_slot) is not None
        )

    def __len__(self):
        return len(self.editions)

    def __getitem__(self, part):
        shown = self.editions[part]
        if not shown:
            return []
        key = "entry-editions", tuple(spec.edition_id for spec in shown)
        return [dict(row) for row in self._shown(key, lambda: self._read(shown))]

    def _read(self, shown):
        rows = published_entries(self.probe, editions=shown)[0]
        if [row["edition_id"] for row in rows] != [spec.edition_id for spec in shown]:
            raise G2IntegrityError("A listed Entry publication has no exact Saved history")
        return rows
