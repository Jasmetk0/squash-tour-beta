"""Bounded pure copy derivations owned by the current SQLite read snapshot."""

from beta_engine.domain.run_archive_copy_derivation import CopyOriginDerivations
from beta_engine.infrastructure.db.native_fork_runtime_state import snapshot_proofs

_DERIVATIONS_KEY = ("archive_copy_expected_derivations",)


def copy_origin_derivations(session):
    """Reuse expectations only; every caller still reads and compares actual rows.

    The existing snapshot guard drops this object after writes, transaction or
    savepoint changes, and scope exit. Pending ORM work gets an unretained map.
    No successful database-validation result is stored here.
    """
    memo = snapshot_proofs(session)
    derivations = memo.get(_DERIVATIONS_KEY)
    if derivations is None:
        derivations = CopyOriginDerivations()
        memo[_DERIVATIONS_KEY] = derivations
    return derivations
