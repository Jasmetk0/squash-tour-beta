"""What the Entry overview shows of the Saved decisions it is built from (result format v2).

A decision in the v2 format holds the open lists only. The list of a drawn
Edition stays in the decision before its Draw, so an overview reads several
decisions, and it follows every Draw, slot and week transition although none of
them changes any of these. The open career keeps what one overview used of
each: the shown columns, the identity of every complete list and the closed
rows. It is used again for the exact row it came from only: an archived row is
authenticated again each time, a row of the Saved window is the loaded object
itself. The next overview drops everything it did not use.
"""

from typing import NamedTuple

from beta_engine.domain.tournaments.entry_portfolio import ClosedEntryList, entry_list_fingerprint
from beta_engine.experiment_gen2 import entry_evidence, history_lookup


class ShownApplication(NamedTuple):
    """What the overview shows of one application."""

    player_id: str
    origin: str
    status: str


def closed_row(edition_id, applications):
    """The row by which a later decision names this complete list; ``None`` for an empty one."""
    if not applications:
        return None
    return ClosedEntryList(edition_id=edition_id, applications=len(applications),
                           fingerprint=entry_list_fingerprint(applications))


class Decision:
    """One Saved decision: its slot, its closed rows and, when asked for, its complete lists."""

    def __init__(self, entry, applications=None):
        self.slot = [entry["week"], entry["ordinal"]]
        self.closed = [ClosedEntryList.model_validate(row) for row in entry["portfolio_result"].get("closed", ())]
        self.lists = None if applications is None else {}
        for app in applications or ():
            self.lists.setdefault(app.edition_id, []).append(app)

    def row(self, edition_id):
        return closed_row(edition_id, self.lists.get(edition_id))


class ShownDecision:
    """The same without the private columns. The identities are of the complete lists."""

    def __init__(self, decision):
        self.slot, self.closed, self.lists = decision.slot, decision.closed, None
        if decision.lists is not None:
            self.rows = {name: decision.row(name) for name in decision.lists}
            self.lists = {name: [ShownApplication(app.player_id, app.origin, app.status) for app in apps]
                          for name, apps in decision.lists.items()}

    def row(self, edition_id):
        return self.rows.get(edition_id)


class SavedDecisions:
    """The decisions of one overview. ``rt.shown_applications`` keeps them for the next one.

    Only used while ``closed_seasons`` is enabled.
    """

    def __init__(self, rt, entry_of, fingerprint):
        self.rt, self.entry_of, self.fingerprint = rt, entry_of, fingerprint
        kept = rt.shown_applications
        self.known = kept if isinstance(kept, dict) else {}
        self.used = {}

    def __call__(self, command, lists=True):
        """One decision. A decision that only closed lists is asked for without its own ``lists``."""
        if command in self.used and (self.used[command][2].lists is not None or not lists):
            return self.used[command][2]
        rt = self.rt
        signed = next((row for row in rt.signed.receipts if row.command_id == command), None)
        known = self.known.get(command)
        if known is None or known[0] != self.fingerprint or lists and known[2].lists is None or not (
                rt.digest_of(signed) == known[1] if signed is not None
                else history_lookup.reread_receipt(rt, command, known[1])):
            digest = None
            if signed is None:
                digest, signed = rt.history_receipt_row(command)
            entry = self.entry_of(signed)
            known = (self.fingerprint, digest or rt.digest_of(signed), ShownDecision(Decision(
                entry, entry_evidence.read_result(rt, entry).applications if lists else None)))
        self.used[command] = known
        return known[2]

    def keep(self):
        self.rt.shown_applications = self.used
