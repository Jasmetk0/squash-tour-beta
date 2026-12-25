"""Scoped L5 runtime flag management for safe verification inside shared processes."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager

_RUNTIME_L2_MOD = "beta_engine.experiment_gen2.runtime_l2"
_RUNTIME_L5_MOD = "beta_engine.experiment_gen2.runtime_l5"


def sync_loaded_runtime_flags() -> None:
    """Keep cached module flags in sync with os.environ after configure_internal_runtime().

    In sharded test runs (such as Fast CI), an earlier L2 test may import ``runtime_l2``
    before ``G2_INCR=1`` is set or with ``G2_CHECK=1``. Updating ``os.environ`` alone leaves
    the module-level booleans stale and makes ``L5Runtime.__init__`` raise ``G2Unsupported``.
    """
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
    """Activate supported L5 profile for archive verification and restore prior flags on exit."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    saved_env = {k: v for k, v in os.environ.items() if k.startswith("G2_") or k == "SQUASH_COMPILED_CANONICAL"}
    l2 = sys.modules.get(_RUNTIME_L2_MOD)
    l5 = sys.modules.get(_RUNTIME_L5_MOD)
    saved_l2 = (l2.SHARE, l2.INCR, l2.CHECK) if l2 is not None else None
    saved_l5 = (l5.LIFE_WINDOW, l5.CHECK) if l5 is not None else None

    configure_internal_runtime()
    sync_loaded_runtime_flags()
    try:
        yield
    finally:
        for key in tuple(os.environ):
            if key.startswith("G2_") or key == "SQUASH_COMPILED_CANONICAL":
                os.environ.pop(key, None)
        os.environ.update(saved_env)
        if saved_l2 is not None and (cur_l2 := sys.modules.get(_RUNTIME_L2_MOD)) is not None:
            cur_l2.SHARE, cur_l2.INCR, cur_l2.CHECK = saved_l2
        if saved_l5 is not None and (cur_l5 := sys.modules.get(_RUNTIME_L5_MOD)) is not None:
            cur_l5.LIFE_WINDOW, cur_l5.CHECK = saved_l5
