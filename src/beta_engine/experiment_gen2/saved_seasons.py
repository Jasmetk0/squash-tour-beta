"""Completed seasons for the dedicated L5 Admin, independent of draft retention."""

import sqlite3
from types import SimpleNamespace

from beta_engine.application.calendar_tour_season_summary import (
    completed_season_indices,
)
from beta_engine.domain.canonical_records import dumped_bytes
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.experiment_gen2 import closing_rule
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import ClosedSeq, digest_text, u_text
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
from beta_engine.experiment_gen2.runtime_l5 import (
    FP_DOMAIN,
    L5Runtime,
    acc_fold,
)

_TRANSITIONS = "tour.transitions"


def _saved_directory(runtime):
    store = runtime.store
    header = store.read_header(runtime.run_id, runtime.head_id, runtime.head_root)
    if (
        header["branch_id"] != runtime.pointer_id
        or header.get("sporting_branch_id", header["branch_id"]) != runtime.branch_id
    ):
        raise G2IntegrityError("Foreign Saved season history")
    summary = store.get_json(header["summary"])
    if summary["kind"] != "g2.l5.summary.v1" or summary["closing_policy"] != closing_rule.policy_of(summary):
        raise G2IntegrityError("Foreign Saved summary")
    tour = store.get_json(header["components"][TOUR_KEY])
    frame = tour["frame"]
    if (
        tour["kind"] != FP_DOMAIN["tour"]
        or frame["run_id"] != runtime.run_id
        or frame["branch_id"] != runtime.branch_id
        or frame["week"] != runtime.signed.week.model_dump(mode="json")
        or digest_text(u_text(L5Runtime._logical(tour))) != header["tour_fingerprint"]
    ):
        raise G2IntegrityError("Saved Tour does not match the signed Run")
    data = summary["closed"][_TRANSITIONS]
    closed = ClosedSeq(_TRANSITIONS, data["base"], data["pages"], data["tail"])
    part = tour["seqs"][_TRANSITIONS]
    if closed.base != part["base"] or closed.root != part["closed_root"]:
        raise G2IntegrityError("Saved transition directory differs from the Tour")
    # Validate frozen page identities as well as segment identities and offsets.
    closed.load(store)
    prefix = closed.element_digests(store)
    window = part["window"]
    if (
        len(prefix) + len(window) != part["count"]
        or acc_fold(GENESIS, prefix) != part["closed_acc"]
        or acc_fold(part["closed_acc"], window) != part["acc"]
    ):
        raise G2IntegrityError("Invalid Saved transition count or accumulator")
    if len(window) != len(runtime.signed.transitions):
        raise G2IntegrityError("Invalid signed transition window")
    with active_writer(configured_writer(store)):
        for digest, row in zip(window, runtime.signed.transitions, strict=True):
            try:
                same = store.get_blob(digest).encode() == dumped_bytes(row)
            except UnicodeEncodeError:  # no stored text has a lone surrogate
                same = False
            if not same:
                raise G2IntegrityError("Saved transition differs from the signed window")
    return prefix


def _closed_indices(runtime, known):
    """``(indices, what each closed transition adds to them)``. ``known`` ones are not read again."""
    rows = {}
    for digest in _saved_directory(runtime):
        rows[digest] = known[digest] if digest in known else completed_season_indices(
            SimpleNamespace(week=runtime.signed.week, transitions=(
                CalendarTourTransition.model_validate_json(runtime.store.get_blob(digest)),)))
    return tuple(index for added in rows.values() for index in added), rows


class SavedSeasons:
    """One immutable prefix result per Admin connection. Never cache draft data.

    There is one transition for every past week. ``carry`` keeps what the single
    transitions said across the successful append of this Admin. An Execute
    leaves the Saved head alone, so the whole result stays. After a Save the
    directory of the new head is proven again.
    """

    def __init__(self):
        self.key = None
        self.indices = ()
        self.source, self.rows = None, {}

    @staticmethod
    def _source(runtime):
        db = runtime.store.db
        return (db, runtime.run_id, runtime.branch_id, runtime.signed.week.calendar,
                db.execute("PRAGMA data_version").fetchone()[0], db.total_changes)

    def holds(self, runtime):
        """Whether nothing was written since the last read."""
        return self.source is not None and self.source == self._source(runtime)

    def carry(self, runtime):
        """After a successful append on a source that ``holds``. Any other writer still ends it."""
        before, self.source = self.source, None
        try:
            source = self._source(runtime)
        except sqlite3.Error:
            return  # the append is already committed; only the kept rows are lost
        if source[:-1] == before[:-1]:
            self.source = source
            key = self._key(runtime)
            if self.key == (*key[:-1], before[-1]):  # the same head, read just before this append
                self.key = key

    @staticmethod
    def _key(runtime):
        db = runtime.store.db
        return (db, runtime.run_id, runtime.pointer_id, runtime.branch_id, runtime.head_id, runtime.head_root,
                db.execute("PRAGMA data_version").fetchone()[0], db.total_changes)

    def project(self, runtime, visible):
        db = runtime.store.db
        key = self._key(runtime)
        if key != self.key or db.in_transaction:
            # Taken before the read: a write of another connection during it must end the rows.
            source = self._source(runtime)
            known = self.rows if self.source == source else {}
            indices, rows = _closed_indices(runtime, known)
            if not db.in_transaction:
                self.indices, self.key = indices, key
                self.source, self.rows = source, rows
        else:
            indices = self.indices
        # The shared projection already includes signed window and final closure.
        return tuple(sorted(set(indices).union(visible)))
