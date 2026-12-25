"""Short gates for the separately launched 1,986-match campaign."""
import json

import pytest

from tests.support.ordinary_campaign_stage import advance, preflight, _campaign, _checked_index, _copy_checkpoint


@pytest.mark.pr_critical
def test_eight_big_fields_and_prior_season_entry_compile_together():
    assert sum(preflight(_campaign())["matches"]) == 1986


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
    plan = {"matches": [0, 2, 1, 1, 1], "source": "synthetic"}
    row = dict(week=26, source="synthetic", matches=["one", "two"])
    assert _checked_index(row, plan) == 2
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
    plan = dict(source="short-source", matches=[0, 1, 1, 1, 1])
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
    clone, restored, index = copy("clean", record, canonical_hash(record))
    assert index == 1 and restored == record
    next_week = _play_segment(clone, request, 2, 3, record["head"])
    assert next_week["saved_head_revision_id"] != record["head"] and not next_week["matches"]
    assert _saved_root(career, record) == record["saved_root"]
