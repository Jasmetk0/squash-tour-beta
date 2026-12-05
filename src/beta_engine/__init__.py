"""Beta Engine package bootstrap."""

__all__ = ["__version__"]
__version__ = "0.1.0"

import os as _os

if _os.environ.get("BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY", "") == "1":  # [EXPERIMENT #1991] opt-in arm F
    from beta_engine.domain.experiment_frozen_history import apply as _freeze_history

    _freeze_history()
