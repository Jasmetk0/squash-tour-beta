"""Short gates for the separately launched 1,986-match campaign."""
import json

import pytest

from tests.support.ordinary_campaign_stage import advance, preflight, _campaign, _checked_index, _copy_checkpoint


@pytest.mark.pr_critical
def test_eight_big_fields_and_prior_season_entry_compile_together():
    counts = preflight(_campaign())["matches"]
    assert counts[:5] == [0, 0, 112, 127, 248]
    assert sum(counts[:5]) == 487 and sum(counts) == 1986


@pytest.mark.smoke
def test_freeze_and_reopen_exact_large_calendar_without_playing_it(tmp_path):
    target = tmp_path / "opening"
    report = advance(target)
    assert report["week"] == 2 and report["matches"] == 0
    assert not report["root_replay"]
    assert (target / "checkpoint.json").exists()
    with pytest.raises(FileExistsError):
        advance(target)


@pytest.mark.pr_critical
def test_checkpoint_rejects_duplicate_ids_and_lost_prior_season_evidence():
    plan = {"matches": [0, 0, 1, 1, 0, 1, 1, 1], "source": "synthetic"}
    row = dict(week=26, source="synthetic", matches=["one", "two"])
    assert _checked_index(row, plan) == 5
    for ids in (["one", "one", "two"], ["one", "one"], ["one", None], "ab"):
        with pytest.raises(ValueError, match="match history"):
            _checked_index(dict(row, matches=ids), plan)
    with pytest.raises(ValueError, match="prior-season"):
        _checked_index(dict(row, week=53, matches=["one", "two", "three"]), plan)


@pytest.mark.smoke
def test_short_real_resume_guards_do_not_enter_the_campaign(tmp_path):
    from beta_engine.domain.run_packages import canonical_hash
    from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _request, _selection, _source
    from tests.support.ordinary_campaign_stage import _play_segment, _saved_root

    original = tmp_path / "short"
    original.mkdir()
    request = _request(_selection(_source(CLOCK, SMALL)))
    career = _create(original, request)
    result = _play_segment(career, request, 1, 2, career.root)
    plan = dict(source="short-source", matches=[0, 0, 1, 0, 0, 1, 1, 1])
    record = dict(week=2, source=plan["source"], matches=[], opening=career.opening,
                  head=result["saved_head_revision_id"])
    record["saved_root"] = _saved_root(career, record)

    def copy(name, data, checksum):
        dest = tmp_path / name
        dest.mkdir()
        (original / "checkpoint.json").write_text(json.dumps(dict(data, manifest_sha256=checksum)), encoding="utf-8")
        return _copy_checkpoint(original, dest, plan)

    with pytest.raises(ValueError, match="manifest changed"):
        copy("changed", dict(record, head="foreign"), canonical_hash(record))
    wrong = dict(record, saved_root="a"*64)
    with pytest.raises(ValueError, match="Saved head"):
        copy("mixed", wrong, canonical_hash(wrong))
    wrong = dict(record, week=26, matches=["false-match"])
    with pytest.raises(ValueError, match="Saved Run boundary"):
        copy("wrong-boundary", wrong, canonical_hash(wrong))
    wrong = dict(record, tour_fingerprint="e"*64)
    with pytest.raises(ValueError, match="Saved Tour"):
        copy("wrong-publication", wrong, canonical_hash(wrong))
    old = dict(record)
    del old["saved_root"]
    _, _, legacy = copy("legacy", old, None)
    assert legacy == 1
    clone, restored, index = copy("clean", record, canonical_hash(record))
    assert index == 1 and restored == record
    next_week = _play_segment(clone, request, 2, 3, record["head"])
    assert next_week["saved_head_revision_id"] != record["head"] and not next_week["matches"]
    assert _saved_root(career, record) == record["saved_root"]


@pytest.mark.smoke
def test_interrupted_final_replay_rechecks_a_copy_without_replaying_the_segment(tmp_path, monkeypatch):
    from subprocess import TimeoutExpired
    from beta_engine.domain.run_packages import canonical_hash
    from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _request, _selection, _source
    from tests.support import ordinary_campaign_stage as stages

    # Shorten only the fixture. The simulation, backup, HTTP cold checks and retry audit stay real.
    request = _request(_selection(_source(CLOCK, SMALL)))
    monkeypatch.setattr(stages, "STOPS", (1, 2, 3))
    monkeypatch.setattr(stages, "_campaign", lambda: request)
    monkeypatch.setattr(stages, "preflight", lambda req: dict(source="small", matches=[0, 0]))
    monkeypatch.setattr(stages, "_create", lambda dest, req, *, players: _create(dest, req))
    first = tmp_path / "first"
    opening = advance(first)
    assert opening["week"] == 2 and not opening["root_replay"]
    previous_manifest = (first / "checkpoint.json").read_bytes()
    source = tmp_path / "interrupted"

    def interrupt(*args, **kwargs):
        raise TimeoutExpired("audit", 3600)

    with monkeypatch.context() as fault:
        fault.setattr(stages, "_replay_from_root", interrupt)
        with pytest.raises(TimeoutExpired):
            advance(source, previous=first)
    ready = source / "replay-ready.json"
    original = ready.read_bytes()
    record = json.loads(original)
    assert record["root_replay"] is False and record["week"] == 3
    assert record["head"] != opening["head"]
    assert record["saved_root"] != json.loads(previous_manifest)["saved_root"]
    assert (first / "checkpoint.json").read_bytes() == previous_manifest
    assert not (source / "checkpoint.json").exists()
    monkeypatch.setattr(stages, "_play_segment", lambda *args: pytest.fail("Retry replayed the segment"))
    with pytest.raises(ValueError, match="private checkpoint"):
        advance(tmp_path / "as-segment", previous=source)
    with pytest.raises(ValueError, match="either"):
        advance(tmp_path / "ambiguous", previous=source, retry_replay=source)
    altered = dict(record, tour_fingerprint="e"*64)
    ready.write_text(json.dumps(altered), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest changed"):
        advance(tmp_path / "changed", retry_replay=source)
    del altered["manifest_sha256"]
    altered["manifest_sha256"] = canonical_hash(altered)
    ready.write_text(json.dumps(altered), encoding="utf-8")
    with pytest.raises(ValueError, match="Saved Tour"):
        advance(tmp_path / "wrong-tour", retry_replay=source)
    assert not (tmp_path / "wrong-tour" / "checkpoint.json").exists()
    ready.write_bytes(original)
    target = tmp_path / "retried"
    report = advance(target, retry_replay=source)
    assert report["root_replay"] and report["head"] == record["head"]
    assert 0 < report["replay_seconds"] <= report["seconds"]
    completed = json.loads((target / "checkpoint.json").read_text(encoding="utf-8"))
    assert completed["root_replay"] and completed["saved_root"] == record["saved_root"]
    assert ready.read_bytes() == original and not (source / "checkpoint.json").exists()


@pytest.mark.smoke
def test_eight_big_fields_stop_at_first_cold_draw_before_any_match(tmp_path):
    opening = tmp_path / "opening"
    draw = tmp_path / "draw"
    advance(opening)
    unchanged = (opening / "checkpoint.json").read_bytes()
    result = advance(draw, previous=opening)
    assert result["week"] == 9 and result["matches"] == 0 and not result["root_replay"]
    assert (opening / "checkpoint.json").read_bytes() == unchanged
    record = json.loads((draw / "checkpoint.json").read_text(encoding="utf-8"))
    plan = preflight(_campaign())
    assert record["first_draw"]["edition"] == plan["first"]
    assert len(record["first_draw"]["draw_input"]) == 64
    clone = tmp_path / "resume"
    clone.mkdir()
    _, copied, index = _copy_checkpoint(draw, clone, plan)
    assert copied["first_draw"] == record["first_draw"] and plan["matches"][index] == 112
    print(f"W52 S1W9 saved and reopened players=592 drawn=240 Q=128 Main=128 matches=0 "
          f"bytes={result['database_bytes']} seconds={result['seconds']:.3f}")


@pytest.mark.pr_critical
def test_replay_retry_cannot_overwrite_the_cold_publication():
    from tests.support.ordinary_campaign_stage import _record_publication

    record = {"week": 11}
    first = dict(ranking="a"*64, editions=1, matches=239, rallies=12000, result_rows=240)
    _record_publication(record, first)
    record["week"] = 26
    second = dict(ranking="b"*64, editions=3, matches=487, rallies=25000, result_rows=490)
    _record_publication(record, second)
    _record_publication(record, dict(second))
    for changed in (dict(second, ranking="e"*64), dict(second, rallies=24999)):
        with pytest.raises(ValueError, match="publication changed"):
            _record_publication(record, changed)
    assert record["publications"] == {"11": first, "26": second}
