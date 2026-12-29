"""Thread-safe scoped L5 runtime flag management for shared processes."""

from __future__ import annotations

import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager

_RUNTIME_L2_MOD = "beta_engine.experiment_gen2.runtime_l2"
_RUNTIME_L5_MOD = "beta_engine.experiment_gen2.runtime_l5"

_ENV_LOCK = threading.RLock()
_ACTIVE_COUNT = 0
_SAVED_BASELINE: tuple[
    dict[str, str | None],
    tuple[bool, bool, bool] | None,
    tuple[int, bool] | None,
] | None = None


def _capture_module_flags() -> tuple[tuple[bool, bool, bool] | None, tuple[int, bool] | None]:
    l2 = sys.modules.get(_RUNTIME_L2_MOD)
    l5 = sys.modules.get(_RUNTIME_L5_MOD)
    saved_l2 = (l2.SHARE, l2.INCR, l2.CHECK) if l2 is not None else None
    saved_l5 = (l5.LIFE_WINDOW, l5.CHECK) if l5 is not None else None
    return saved_l2, saved_l5


def _env_delta(before: dict[str, str]) -> dict[str, str | None]:
    """Capture exact prior values for every os.environ key added, changed, or deleted."""
    current = os.environ
    return {key: before.get(key) for key in (set(before) | set(current)) if before.get(key) != current.get(key)}


def _sync_loaded_flags_locked() -> None:
    l2 = sys.modules.get(_RUNTIME_L2_MOD)
    if l2 is not None:
        l2.SHARE = os.environ.get("G2_SHARE") == "1"
        l2.INCR = os.environ.get("G2_INCR") == "1"
        l2.CHECK = os.environ.get("G2_CHECK") == "1"
    l5 = sys.modules.get(_RUNTIME_L5_MOD)
    if l5 is not None:
        l5.LIFE_WINDOW = int(os.environ.get("G2_L5_LIFE", "0"))
        l5.CHECK = os.environ.get("G2_L5_CHECK") == "1"


def _restore_baseline_locked(
    baseline: tuple[dict[str, str | None], tuple[bool, bool, bool] | None, tuple[int, bool] | None],
) -> None:
    env_delta, saved_l2, saved_l5 = baseline
    for key, prior_value in env_delta.items():
        if prior_value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = prior_value
    # Sync first so runtime modules imported for the first time *inside* the context
    # are reset to the restored os.environ instead of keeping stale L5 verification flags.
    _sync_loaded_flags_locked()
    if saved_l2 is not None and (cur_l2 := sys.modules.get(_RUNTIME_L2_MOD)) is not None:
        cur_l2.SHARE, cur_l2.INCR, cur_l2.CHECK = saved_l2
    if saved_l5 is not None and (cur_l5 := sys.modules.get(_RUNTIME_L5_MOD)) is not None:
        cur_l5.LIFE_WINDOW, cur_l5.CHECK = saved_l5


def sync_loaded_runtime_flags() -> None:
    """Keep cached module flags in sync with os.environ after configure_internal_runtime()."""
    with _ENV_LOCK:
        _sync_loaded_flags_locked()


@contextmanager
def configured_l5_verification_env() -> Iterator[None]:
    """Reference-counted, thread-safe L5 verification environment.

    - Snapshots exact os.environ delta on 0 -> 1 entry so performance_profile.apply()
      and G2_* mutations never leak to other tests or callers (including CI settings_digest).
    - Rolls back partial os.environ mutations immediately if initialization raises.
    - On 1 -> 0 exit, restores exact os.environ delta AND resets both pre-existing and
      newly imported runtime_l2/runtime_l5 modules.
    """
    global _ACTIVE_COUNT, _SAVED_BASELINE
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    with _ENV_LOCK:
        if _ACTIVE_COUNT == 0:
            env_before = dict(os.environ)
            saved_l2, saved_l5 = _capture_module_flags()
            try:
                configure_internal_runtime()
                _sync_loaded_flags_locked()
            except BaseException:
                _restore_baseline_locked((_env_delta(env_before), saved_l2, saved_l5))
                raise
            _SAVED_BASELINE = (_env_delta(env_before), saved_l2, saved_l5)
        else:
            _sync_loaded_flags_locked()
        _ACTIVE_COUNT += 1
    try:
        yield
    finally:
        with _ENV_LOCK:
            _ACTIVE_COUNT = max(0, _ACTIVE_COUNT - 1)
            if _ACTIVE_COUNT == 0 and _SAVED_BASELINE is not None:
                baseline = _SAVED_BASELINE
                _SAVED_BASELINE = None
                _restore_baseline_locked(baseline)
