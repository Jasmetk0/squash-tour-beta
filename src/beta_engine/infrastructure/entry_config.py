"""Loaders for entry/acceptance tuning config."""

from __future__ import annotations

from pathlib import Path

from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.infrastructure.safe_config_paths import load_trusted_json_object


def _load_json(path: str | Path, *, trusted_root: Path | None = None) -> dict:
    source = Path(path)
    root = source.parent if trusted_root is None else Path(trusted_root)
    return load_trusted_json_object(source, root)


def load_entry_tuning_config(
    path: str | Path = "config/balance/entry_tuning.json",
    *,
    trusted_root: Path | None = None,
) -> EntryTuningConfig:
    return EntryTuningConfig.model_validate(_load_json(path, trusted_root=trusted_root))
