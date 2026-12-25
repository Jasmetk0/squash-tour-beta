"""Short gates for the separately launched 1,986-match campaign."""
import pytest

from tests.support.ordinary_campaign_stage import advance, preflight, _campaign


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
