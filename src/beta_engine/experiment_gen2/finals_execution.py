"""An internal W61 Execute can consume its own checked Preview exactly once."""

from contextlib import contextmanager

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_finals_entry import FinalsEntry
from beta_engine.experiment_gen2.ledger import G2ConflictError


def _position(rt):
    rt._check_head()
    db = rt.store.db
    return (
        rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root,
        rt.cp_fp, rt.tour_fingerprint, rt.draft_version, db.total_changes,
        db.execute("PRAGMA data_version").fetchone()[0],
    )


class ConfirmedFinals(FinalsEntry):
    """Apply has no side effects for Finals. Only the authenticated receipt is journaled.

    The service is private to one synchronous Execute. No result from an earlier
    HTTP request is accepted. Changes during preparation or before acquiring the
    SQLite writer lock invalidate the whole operation, even at an unchanged HEAD.
    """

    def __init__(self, runtime):
        super().__init__(runtime)
        self.position = _position(runtime)
        self.prepared = None

    def require_same(self):
        if self.position != _position(self.runtime):
            raise G2ConflictError("History changed during Finals selection")

    def _apply(self, session, ctx, state, authority, command, **kwargs):
        if kwargs.get("persist") is False:
            planned, impact = super()._apply(session, ctx, state, authority, command, **kwargs)
            self.require_same()
            if planned is not state or self.prepared is not None:
                raise G2ConflictError("Unexpected Finals preparation")
            self.prepared = command, state, impact, canonical_hash(impact)
            return planned, impact

        self.require_same()
        if self.prepared is None:
            raise G2ConflictError("Missing internal Finals preview")
        original, source, impact, expected = self.prepared
        self.prepared = None
        candidate, successor = kwargs["transition_candidate"]
        if (command is not original or state is not source or state is not self.runtime.state
                or candidate is not impact or successor is not None or canonical_hash(impact) != expected):
            raise G2ConflictError("Internal Finals preview changed")
        return state, impact


@contextmanager
def confirming(rt):
    if rt._finals_execution is not None:
        raise G2ConflictError("Nested Finals confirmation")
    rt._finals_execution = ConfirmedFinals(rt)
    try:
        yield
    finally:
        rt._finals_execution = None
