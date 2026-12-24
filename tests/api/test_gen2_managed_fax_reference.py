"""The complete FAX reference season as an ordinary managed career over real HTTP."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2 import native_fax_v03_season as season
from tests.support.gen2_managed import call, create, route, serve_managed

PROFILE = "fax-reference-v03-season-v1"


def test_shipped_design_is_the_reviewed_reference():
    reviewed = Path(__file__).resolve().parents[1] / "support/fax_reference_season_v03.json"
    assert season.DEFAULT_DESIGN_PATH.read_bytes() == reviewed.read_bytes()
    assert season.DEFAULT_DESIGN_PATH.parent == Path(season.__file__).resolve().parent


def test_profile_is_the_unchanged_reviewed_season_in_date_order():
    profile = profiles.resolve_profile(PROFILE)
    expected = season.build_fax_v03_portfolio_document(
        season.load_fax_v03_design(), profile.clock, chronological_closure=True)
    listed = profiles.listed_profiles()[-1]
    assert listed == profile.capability()
    assert listed["source_fingerprint"] == expected.source_fingerprint
    ids = [row["edition_id"] for row in listed["edition_portfolio"]]
    assert len(ids) == len(set(ids)) == 76
    assert set(ids) == {entity.source_entity_id for entity in expected.entities}
    labels = [row["label"] for row in listed["edition_portfolio"]]
    assert [label[:6] for label in labels] == sorted(label[:6] for label in labels)
    assert labels[-1] == "S2 W55 · FAX World Tour Finals"
    # The older portfolio keeps its order and plain names.
    assert [row["label"] for row in profiles.PORTFOLIO_PROFILE.capability()["edition_portfolio"]] == [
        "Generated native portfolio A", "Generated native portfolio B"]


def test_career_with_1040_players_opens_and_survives_a_restart(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, __):
        run = create(client, "FAX reference", PROFILE, "fax-reference-creation")
        opened = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert sum(player["status"] == "active" for player in opened["players"]) <= len(opened["players"]) == 1040
        week = opened["state"]["week"]
        assert (week["season_index"], week["week"], week["calendar"]["weeks_per_year"]) == (0, 1, 61)
        assert "pending_auto_entry" not in opened
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": [run]}
        again = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert again == opened


def test_catalogue_refuses_a_career_of_another_package(tmp_path):
    path = tmp_path / "career.sqlite"
    preview = profiles.opening(path, "Other", profiles.ENTRY_PORTFOLIO)
    profiles.opening(path, "Other", profiles.ENTRY_PORTFOLIO, confirmation=preview["preview_fingerprint"])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM l5_revisions").fetchone() == (1,)
    profiles.inspect_identity(path, "Other", profiles.ENTRY_PORTFOLIO)
    with pytest.raises(ValueError, match="reviewed synthetic package"):
        profiles.inspect_identity(path, "Other", PROFILE)
