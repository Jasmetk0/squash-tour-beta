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
    dict[str, str],
    tuple[bool, bool, bool] | None,
    tuple[int, bool] | None,
] | None = None


def _is_runtime_env_key(key: str) -> bool:
    return key.startswith("G2_") or key == "SQUASH_COMPILED_CANONICAL"


def _capture_baseline() -> tuple[
    dict[str, str],
    tuple[bool, bool, bool] | None,
    tuple[int, bool] | None,
]:
    saved_env = {k: v for k, v in os.environ.items() if _is_runtime_env_key(k)}
    l2 = sys.modules.get(_RUNTIME_L2_MOD)
    l5 = sys.modules.get(_RUNTIME_L5_MOD)
    saved_l2 = (l2.SHARE, l2.INCR, l2.CHECK) if l2 is not None else None
    saved_l5 = (l5.LIFE_WINDOW, l5.CHECK) if l5 is not None else None
    return saved_env, saved_l2, saved_l5


def _restore_baseline(
    baseline: tuple[dict[str, str], tuple[bool, bool, bool] | None, tuple[int, bool] | None],
) -> None:
    saved_env, saved_l2, saved_l5 = baseline
    for key in tuple(os.environ):
        if _is_runtime_env_key(key):
            os.environ.pop(key, None)
    os.environ.update(saved_env)
    if saved_l2 is not None and (cur_l2 := sys.modules.get(_RUNTIME_L2_MOD)) is not None:
        cur_l2.SHARE, cur_l2.INCR, cur_l2.CHECK = saved_l2
    if saved_l5 is not None and (cur_l5 := sys.modules.get(_RUNTIME_L5_MOD)) is not None:
        cur_l5.LIFE_WINDOW, cur_l5.CHECK = saved_l5


def sync_loaded_runtime_flags() -> None:
    """Keep cached module flags in sync with os.environ after configure_internal_runtime()."""
    with _ENV_LOCK:
        l2 = sys.modules.get(_RUNTIME_L2_MOD)
        if l2 is not None:
            l2.SHARE = os.environ.get("G2_SHARE") == "1"
            l2.INCR = os.environ.get("G2_INCR") == "1"
            l2.CHECK = os.environ.get("G2_CHECK") == "1"
        l5 = sys.modules.get(_RUNTIME_L5_MOD)
        if l5 is not None:
            l5.LIFE_WINDOW = int(os.environ.get("G2_L5_LIFE", "0"))
            l5.CHECK = os.environ.get("G2_L5_CHECK") == "1"


@contextmanager
def configured_l5_verification_env() -> Iterator[None]:
    """Reference-counted, thread-safe L5 verification environment.

    Multiple concurrent threads (e.g. parallel archive verification jobs) safely share
    the active L5 flags; the pre-entry baseline is captured once by the first entrant
    and restored only when the final concurrent holder exits.
    """
    global _ACTIVE_COUNT, _SAVED_BASELINE
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    with _ENV_LOCK:
        if _ACTIVE_COUNT == 0:
            _SAVED_BASELINE = _capture_baseline()
        configure_internal_runtime()
        sync_loaded_runtime_flags()
        _ACTIVE_COUNT += 1
    try:
        yield
    finally:
        with _ENV_LOCK:
            _ACTIVE_COUNT = max(0, _ACTIVE_COUNT - 1)
            if _ACTIVE_COUNT == 0 and _SAVED_BASELINE is not None:
                baseline = _SAVED_BASELINE
                _SAVED_BASELINE = None
                _restore_baseline(baseline)
