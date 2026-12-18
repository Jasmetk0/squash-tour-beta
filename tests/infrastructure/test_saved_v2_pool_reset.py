"""Protect cached Saved SQLite reads at the actual SQLAlchemy pool boundary."""

import warnings

from sqlalchemy import create_engine
from sqlalchemy.exc import SADeprecationWarning
from sqlalchemy.pool import QueuePool

from beta_engine.infrastructure.db import saved_v2_hooks as hooks


def test_sqlalchemy2_pool_reset_clears_cached_snapshot_without_legacy_adapter(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'saved-pool.sqlite'}",
                           poolclass=QueuePool, pool_size=1, max_overflow=0)
    try:
        connection = engine.raw_connection()
        state = connection.info[hooks._STATE]
        current = state.epoch
        state.cache = object()
        with warnings.catch_warnings(record=True) as recorded:
            warnings.simplefilter("always", SADeprecationWarning)
            connection.close()
        # The shared hook must still invalidate on both reset and check-in.
        assert state.epoch == current + 2 and state.cache is None
        assert not any(issubclass(w.category, SADeprecationWarning) and "PoolEvents.reset" in str(w.message)
                       for w in recorded)

        reopened = engine.raw_connection()
        try:
            assert reopened.info[hooks._STATE] is state and state.cache is None
        finally:
            reopened.close()
    finally:
        engine.dispose()
