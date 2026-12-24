"""The portable runtime gets an explicit, versioned subset of tracked inputs."""

import json
from pathlib import Path
import subprocess

import pytest

from tools.desktop.build_preview import stage_preview_config, tracked_copy


def test_restricted_config_and_version_guard(tmp_path):
    root = tmp_path / "repo"
    (root / "tools/desktop").mkdir(parents=True)
    (root / "config").mkdir()
    approved = "config/a.json"
    seed = root / approved
    seed.write_bytes(b"{}")
    (root / "config/private.json").write_bytes(b"{}")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    git("init", "--quiet")
    git("add", "config")
    git("-c", "user.name=Preview", "-c", "user.email=preview@example.invalid", "commit", "-qm", "seed")
    manifest = root / "tools/desktop/preview_config.json"
    manifest.write_text(json.dumps({approved: git("rev-parse", "HEAD:" + approved)}), encoding="utf-8")
    seed.write_bytes(b"uncommitted")
    target = tmp_path / "target"
    assert stage_preview_config(root, target) == 1
    assert (target / approved).read_bytes() == b"{}"
    assert not (target / "config/private.json").exists()
    with pytest.raises(ValueError, match="fresh"):
        stage_preview_config(root, target)
    with pytest.raises(ValueError, match="Only source"):
        tracked_copy(root, target, "config")
    manifest.write_text(json.dumps({approved: "0" * 40}), encoding="utf-8")
    with pytest.raises(ValueError, match="Unreviewed"):
        stage_preview_config(root, tmp_path / "bad")


def test_reviewed_world_is_fax_only():
    root = Path(__file__).resolve().parents[2]
    items = json.loads((root / "tools/desktop/preview_config.json").read_text(encoding="utf-8"))
    assert {p for p in items if not p.startswith("config/world_packages/official_fax_world/")} == {
        "config/balance/entry_tuning.json", "config/calendar/season_2027.json",
        "config/player_generation/manual_player_overrides.json", "config/player_generation/player_identity.json",
        "config/points/mvp_points.json", "config/tournament_templates/mvp_templates.json",
    }
    assert "config/world_packages/official_fax_world/world.json" in items
