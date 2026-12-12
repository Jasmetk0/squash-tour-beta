"""EXPERIMENT — DO NOT MERGE. Private ranking digests during one strict L5 event decode."""
from collections import UserDict

from beta_engine.domain import replay_scope
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)

_LIMIT = 64  # Two entries per Edition in the common case. Overflow simply recomputes.
_TYPES = (CalendarOfficialRankingSnapshot, TournamentRankingSnapshotAuthority)


class _Digests(dict):
    """identity_value verifies object identity and retains the object to prevent id reuse."""

    def __setitem__(self, key, pair):
        obj, digest = pair
        if key[1] == "fingerprint" and type(obj) in _TYPES and type(digest) is str and len(self) < _LIMIT:
            super().__setitem__(key, pair)


class _EventMemo(UserDict):
    """Discard writes to other replay tables, including checked proofs and composite values."""

    def __setitem__(self, key, value):
        if key == "identity":
            super().__setitem__(key, value)


def validate_event(adapter, text):
    # The strict JSON reader creates these objects privately. No caller-owned model
    # or mutable run_calendar escapes until all validators finish and the memo is gone.
    # An enclosing replay (including Restore/audit) must neither supply nor retain values.
    digests = _Digests()
    token = replay_scope._memo.set(_EventMemo(identity=digests))
    try:
        return adapter.validate_json(text)
    finally:
        replay_scope._memo.reset(token)
        digests.clear()
