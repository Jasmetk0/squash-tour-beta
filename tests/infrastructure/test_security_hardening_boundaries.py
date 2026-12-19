"""Focused boundary tests for Security Hardening 1.0 (Issue #2250)."""

from __future__ import annotations

import errno
import json
import logging
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from beta_engine.api.safe_errors import (
    ErrorDetail,
    safe_internal_http_error,
    sanitize_public_error_message,
)
from beta_engine.infrastructure.entry_config import load_entry_tuning_config
from beta_engine.infrastructure.points_config import load_points_config
from beta_engine.infrastructure.safe_config_paths import (
    load_trusted_json_object,
    open_trusted_json_config,
)
from beta_engine.infrastructure.tournament_config import (
    load_season_calendar,
    load_tournament_templates_config,
)
from beta_engine.infrastructure.world_config import (
    load_countries_config,
    load_manual_player_overrides_config,
    load_player_identity_config,
)

pytestmark = pytest.mark.pr_critical


def _try_symlink(link: Path, target: Path, *, is_dir: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not supported in this environment")


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _minimal_country_payload() -> dict:
    return {
        "countries": [
            {
                "code": "AAA",
                "name": "Alpha",
                "region": "EUROPE",
                "population": 1_000_000,
                "squash_popularity": 4,
                "squash_access": 3,
                "development_quality": 4,
                "competition_quality": 4,
                "elite_support": 3,
                "squash_tradition": 3,
            }
        ]
    }


def _minimal_identity_payload() -> dict:
    return {
        "given_names": ["Alex"],
        "family_names": ["Smith"],
        "play_styles": ["all_court"],
        "archetypes": ["balanced"],
        "growth_curves": ["standard"],
    }


def _minimal_points_payload() -> dict:
    return {"point_distributions": {"std": {"winner": 100}}}


def test_open_trusted_json_config_loads_valid_object(tmp_path: Path) -> None:
    target = _write_json(tmp_path / "nested" / "valid.json", {"ok": True, "count": 2})

    assert open_trusted_json_config(target, tmp_path) == {"ok": True, "count": 2}
    assert load_trusted_json_object(target, tmp_path) == {"ok": True, "count": 2}


def test_load_trusted_json_object_rejects_non_object_root(tmp_path: Path) -> None:
    target = _write_json(tmp_path / "list.json", [1, 2, 3])

    with pytest.raises(ValueError, match="JSON object"):
        load_trusted_json_object(target, tmp_path)


def test_open_trusted_json_config_rejects_symlink_file(tmp_path: Path) -> None:
    real = _write_json(tmp_path / "real.json", {"ok": True})
    link = tmp_path / "link.json"
    _try_symlink(link, real)

    with pytest.raises(ValueError, match="symlink"):
        open_trusted_json_config(link, tmp_path)


def test_open_trusted_json_config_rejects_symlink_parent(tmp_path: Path) -> None:
    real_dir = tmp_path / "real"
    _write_json(real_dir / "config.json", {"ok": True})
    alias = tmp_path / "alias"
    _try_symlink(alias, real_dir, is_dir=True)

    with pytest.raises(ValueError, match="symlink"):
        open_trusted_json_config(alias / "config.json", tmp_path)


def test_open_trusted_json_config_rejects_symlink_trusted_root(tmp_path: Path) -> None:
    real_dir = tmp_path / "real"
    target = _write_json(real_dir / "config.json", {"ok": True})
    alias = tmp_path / "alias_root"
    _try_symlink(alias, real_dir, is_dir=True)

    with pytest.raises(ValueError, match="trusted root"):
        open_trusted_json_config(target, alias)


def test_open_trusted_json_config_rejects_traversal_and_null_byte(tmp_path: Path) -> None:
    inner = tmp_path / "inner"
    inner.mkdir()
    _write_json(tmp_path / "config.json", {"ok": True})

    with pytest.raises(ValueError, match="without traversal"):
        open_trusted_json_config(inner / ".." / "config.json", tmp_path)
    with pytest.raises(ValueError, match="without traversal"):
        open_trusted_json_config(tmp_path / "bad\x00.json", tmp_path)


def test_open_trusted_json_config_rejects_outside_root(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = _write_json(tmp_path / "outside.json", {"ok": True})

    with pytest.raises(ValueError, match="trusted root"):
        open_trusted_json_config(outside, allowed)


def test_open_trusted_json_config_rejects_non_json_suffix(tmp_path: Path) -> None:
    text_file = tmp_path / "notes.txt"
    text_file.write_text('{"ok": true}', encoding="utf-8")

    with pytest.raises(ValueError, match="regular JSON file"):
        open_trusted_json_config(text_file, tmp_path)


def test_open_trusted_json_config_rejects_directory_target(tmp_path: Path) -> None:
    directory = tmp_path / "folder.json"
    directory.mkdir()

    with pytest.raises(ValueError, match="regular JSON file"):
        open_trusted_json_config(directory, tmp_path)


def test_open_trusted_json_config_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="unavailable"):
        open_trusted_json_config(tmp_path / "missing.json", tmp_path)


def test_open_trusted_json_config_maps_eloop_to_value_error(tmp_path: Path) -> None:
    target = _write_json(tmp_path / "valid.json", {"ok": True})
    eloop = OSError(errno.ELOOP, os.strerror(errno.ELOOP))

    with (
        patch("beta_engine.infrastructure.safe_config_paths.os.open", side_effect=eloop),
        pytest.raises(ValueError, match="not a symlink"),
    ):
        open_trusted_json_config(target, tmp_path)


def test_hardened_config_loaders_load_valid_and_reject_symlinks(tmp_path: Path) -> None:
    entry_file = _write_json(tmp_path / "entry.json", {})
    points_file = _write_json(tmp_path / "points.json", _minimal_points_payload())
    countries_file = _write_json(tmp_path / "countries.json", _minimal_country_payload())
    identity_file = _write_json(tmp_path / "identity.json", _minimal_identity_payload())
    overrides_file = _write_json(tmp_path / "overrides.json", {"overrides": []})
    templates_payload = load_tournament_templates_config().model_dump(mode="json")
    templates_file = _write_json(tmp_path / "templates.json", templates_payload)

    assert load_entry_tuning_config(entry_file, trusted_root=tmp_path) is not None
    assert "std" in load_points_config(points_file, trusted_root=tmp_path)
    assert load_countries_config(countries_file, trusted_root=tmp_path).countries[0].code == "AAA"
    assert load_player_identity_config(identity_file, trusted_root=tmp_path).given_names == ["Alex"]
    assert load_manual_player_overrides_config(overrides_file, trusted_root=tmp_path).overrides == []
    assert len(load_tournament_templates_config(templates_file, trusted_root=tmp_path).templates) >= 1

    link = tmp_path / "linked.json"
    _try_symlink(link, entry_file)
    for loader in (
        load_entry_tuning_config,
        load_points_config,
        load_countries_config,
        load_player_identity_config,
        load_manual_player_overrides_config,
        load_tournament_templates_config,
    ):
        with pytest.raises(ValueError, match="symlink"):
            loader(link, trusted_root=tmp_path)


def test_hardened_config_loaders_reject_outside_trusted_root(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = _write_json(tmp_path / "outside.json", {})

    for loader in (
        load_entry_tuning_config,
        load_points_config,
        load_countries_config,
        load_player_identity_config,
        load_manual_player_overrides_config,
        load_tournament_templates_config,
    ):
        with pytest.raises(ValueError, match="trusted root"):
            loader(outside, trusted_root=allowed)


def test_hardened_config_loaders_reject_traversal_without_trusted_root(tmp_path: Path) -> None:
    inner = tmp_path / "inner"
    inner.mkdir()
    _write_json(tmp_path / "cfg.json", {})
    bad_path = inner / ".." / "cfg.json"

    for loader in (
        load_entry_tuning_config,
        load_points_config,
        load_countries_config,
        load_player_identity_config,
        load_manual_player_overrides_config,
    ):
        with pytest.raises(ValueError, match="without traversal"):
            loader(bad_path)


@pytest.mark.parametrize("season", ["2027", "../../etc", True, False, 0, -5, 10000, 2027.0])
def test_safe_tournament_config_season_selector(season: object) -> None:
    with pytest.raises(ValueError, match="season must be an integer between 1 and 9999"):
        load_season_calendar(season=season)  # type: ignore[arg-type]


def test_load_season_calendar_falls_back_on_absent_season_without_exists_probe() -> None:
    calendar = load_season_calendar(season=2099)
    assert calendar.season == 2099
    assert len(calendar.events) >= 1


def test_safe_internal_http_error_logs_traceback_and_hides_internals(
    caplog: pytest.LogCaptureFixture,
) -> None:
    logger = logging.getLogger("beta_engine.test.safe_errors")
    detail = ErrorDetail(code="internal_test_error", message="Internal operation failure")

    with caplog.at_level(logging.ERROR, logger=logger.name):
        try:
            raise RuntimeError("boom at /etc/secret/db.sqlite")
        except RuntimeError:
            http_error = safe_internal_http_error(logger, "sample operation", detail)

    assert http_error.status_code == 500
    assert http_error.detail == {"code": "internal_test_error", "message": "Internal operation failure"}
    assert "/etc/secret" not in str(http_error.detail)
    assert "boom" not in str(http_error.detail)
    assert any("Unhandled sample operation failure" in rec.message for rec in caplog.records)
    assert any(rec.exc_info is not None for rec in caplog.records)


def test_sanitize_public_error_message_strips_paths_and_tracebacks() -> None:
    fallback = "Operation failed"

    unix_msg = "Could not open /home/operator/data/state.sqlite for reading"
    cleaned_unix = sanitize_public_error_message(unix_msg, fallback)
    assert "/home/operator" not in cleaned_unix
    assert "[redacted path]" in cleaned_unix

    win_msg = r"Missing file C:\Users\admin\squash\run.db"
    cleaned_win = sanitize_public_error_message(win_msg, fallback)
    assert "C:\\Users" not in cleaned_win
    assert "[redacted path]" in cleaned_win

    etc_msg = "Denied reading /etc/passwd"
    assert "/etc/passwd" not in sanitize_public_error_message(etc_msg, fallback)

    tb_msg = 'Traceback (most recent call last):\n  File "/srv/app/main.py", line 10, in f\nValueError: x'
    assert sanitize_public_error_message(tb_msg, fallback) == fallback

    frame_msg = 'File "/srv/app/main.py", line 10, in run failed'
    assert sanitize_public_error_message(frame_msg, fallback) == fallback

    assert sanitize_public_error_message("   ", fallback) == fallback
    assert sanitize_public_error_message(None, fallback) == fallback


def test_sanitize_public_error_message_preserves_clean_domain_messages() -> None:
    assert sanitize_public_error_message("Season 2000/01 is already active", "fallback") == (
        "Season 2000/01 is already active"
    )
    msg = "v2 node abc123def456 does not match its digest"
    assert sanitize_public_error_message(msg, "fallback") == msg
