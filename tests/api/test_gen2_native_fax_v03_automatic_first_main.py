"""Actual automatic first Main on the unlocated native FAX v0.3 source."""
from types import SimpleNamespace
from math import exp

import pytest

from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.entries.engine import EntryEngine
from beta_engine.domain.entries.models import EntryTarget, EntryTuningConfig
from beta_engine.domain.players.models import HiddenCareerTraits, Player
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import native_fax_v03_reference as source
from beta_engine.experiment_gen2.native_fax_v03_first_entry import AUTO_SCHEMA, COMMAND_ID, SCHEMA
from tests.api.test_gen2_native_fax_v03_publication import document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


@pytest.mark.pr_critical
def test_shared_scoring_preserves_located_formula_and_omits_unknown_travel():
    traits = HiddenCareerTraits(
        potential_ceiling=90, growth_curve="normal", professionalism=.5, ambition=.6,
        travel_tolerance=.9, schedule_aggression=.3, injury_proneness=.2, resilience=.6,
    )
    player = Player(
        player_id="test-player", name="Test Player", age=27, nationality="CZE",
        technique=70, movement=70, physical=70, mental=70, consistency=70, clutch=70,
        recovery=70, play_style="test", archetype="test", hidden_career_traits=traits,
    )
    tuning = EntryTuningConfig(category_prestige={"B": .2, "G": .4})
    engine = EntryEngine(DeterministicRng(123), tuning)
    rng = engine.rng.branch(SeedScope.WEEK, 1999, 57, "TEST", 1)
    event = SimpleNamespace(event_id="TEST", week=3, host_country="CZE", region="EUROPE")
    template = SimpleNamespace(tour_level="WORLD_TOUR", category="B")
    country = SimpleNamespace(code="CZE")
    located = engine.decide_entry(player=player, player_country=country, event=event,
                                  template=template, event_rng=rng)
    # Exact legacy score formula, including both travel terms and rounding.
    quality = 70 / 99
    strength = .5 * .58 + .5 * .42
    prestige = .5 * .4 + .2 * .6
    expected = (-.2 + quality * .36 + strength * .18 + prestige * .14
                + 1.0 * .12 + .6 * .08 + .5 * .04 + .3 * .05 + .9 * .04 + 1.0 * .03)
    assert located.entry_score == round(expected, 6)
    assert located.entry_probability == round(1 / (1 + exp(-expected)), 6)
    assert located.travel_score == 1.0
    args = {"event_id": "TEST", "week": 3, "tour_level": "WORLD_TOUR", "category": "B", "event_rng": rng}
    neutral = engine.decide_unlocated_entry(player=player, **args)
    assert neutral.travel_score is None and neutral.travel_evidence == "not_configured"
    assert neutral.entry_score == round(expected - .12 - .9 * .04, 6)
    changed_player = player.model_copy(update={
        "nationality": "USA", "hidden_career_traits": traits.model_copy(update={"travel_tolerance": .1}),
    })
    assert engine.decide_unlocated_entry(player=changed_player, **args) == neutral
    assert engine.decide_unlocated_entry(player=player, **{**args, "category": "G"}).entry_score > neutral.entry_score


@pytest.mark.smoke
def test_native_automatic_main_has_no_caller_roster_and_is_signed_replayable(tmp_path):
    previous = document()
    ref = source.NativeFaxV03Reference(previous)
    kwargs = dict(design=previous.entities[0].payload["design"], clock=ref.announcement.calendar,
                  target_season_index=1, publication_enabled=True, entry_enabled=True)
    manual = source.build_document(**kwargs)
    doc = source.build_document(**kwargs, automatic_entry_enabled=True)
    assert doc.source_version == 4 and doc.source_fingerprint != manual.source_fingerprint
    assert source.validate_document(doc, ref.announcement.calendar).automatic_entry_enabled
    assert not source.validate_document(manual, ref.announcement.calendar).automatic_entry_enabled
    policy = doc.entities[0].payload["automatic_entry_policy"]
    assert policy["location"] == "not_configured"
    assert policy["tuning"]["category_prestige"]["B"] < policy["tuning"]["category_prestige"]["G"]
    with pytest.raises(ValueError):
        source.build_document(**{**kwargs, "entry_enabled": False}, automatic_entry_enabled=True)
    path, db = tmp_path / "source.json", tmp_path / "auto-main.sqlite"
    path.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--name", "FAX v03 automatic Main", "--world", "official_fax_world",
            "--players", "24", "--seed", "802", "--year", "1999",
            "--weeks", "61", "--offset", "37", "--seasons", "2", "--edition-package", path)
    creation = run_cli(*args)
    opening = run_cli(*args, "--confirm", creation["preview_fingerprint"])
    path.unlink()
    career = NativeCareer(db, opening)
    data = {"schema_version": AUTO_SCHEMA}
    with career.serve() as tour:
        for week in range(2, 58):
            tour.step("transition", f"automatic-w{week}")
            signed = tour.save()
            assert signed["fax_reference_first_main"] is None
        assert signed["state"]["week"]["season_index"] == 0
        assert signed["state"]["week"]["week"] == 57
        tour.review("resolve-live-entry", COMMAND_ID, data={"schema_version": SCHEMA, "applications": []}, expected=409)
        tour.review("resolve-live-entry", COMMAND_ID, data={**data, "applications": []}, expected=409)
        reviewed = tour.review("resolve-live-entry", COMMAND_ID, data=data)
        assert tour.review("resolve-live-entry", COMMAND_ID, data=data) == reviewed
        result = tour.execute(reviewed)
        entry = result["entry"]
        assert entry["input_mode"] == "automatic_unlocated" and entry["location"] == "not_configured"
        assert entry["automatic_policy_fingerprint"] == canonical_hash(policy)
        assert len(entry["open_event_ids"]) == 4
        counts = entry["target_counts"]
        assert sum(counts.values()) == entry["eligible_pair_count"]
        assert counts[EntryTarget.NONE.value] > 0
        submissions = entry["submission_batch"]["submissions"]
        assert 0 < len(submissions) == counts[EntryTarget.MAIN.value] + counts[EntryTarget.QUALIFICATION.value]
        assert all(row["entry_window"] == "main" for row in submissions)
        assert len({(row["player_id"], row["event_id"]) for row in submissions}) == len(submissions)
        assert all(row["event_id"] in entry["open_event_ids"] for row in submissions)
        assert tour.view()["fax_reference_first_main"] is None
        assert not tour.view()["saved"]
    with career.serve() as tour:
        assert tour.view()["fax_reference_first_main"] is None
        saved = tour.save()
        assert saved["fax_reference_first_main"] == entry
        assert saved["state"]["editions"] == []
    with career.serve() as tour:
        view = tour.view()
        assert view["fax_reference_first_main"] == entry
        assert view["saved_head_revision_id"] == saved["saved_head_revision_id"]
        tour.review("resolve-live-entry", COMMAND_ID, data=data, expected=409)
        tour.review("transition", "cannot-advance", expected=409)
    assert career.audit()["started_at"] == career.root
