"""Non-playing checks on the real compiled package. Full play is an explicit CLI operation."""
from collections import Counter

import pytest

from tests.support.dense_w52 import campaign, preflight

pytestmark = pytest.mark.pr_critical


def test_dense_season_compiles_with_joint_sites_and_prior_season_entry():
    _, request, players = campaign()
    totals = preflight(request)
    assert players == 384 and len(request.editions) == 44
    groups = Counter(i.profile.joint_entry.group_id for i in request.editions if i.profile.joint_entry)
    assert len(groups) == 9 and set(groups.values()) == {3}
    assert all(not i.profile.main_close_declines for i in request.editions)
    assert (totals[9], totals[10]) == (28+12+28, 31+27+27)
    assert (totals[11], totals[12]) == (21, 55)
    assert (totals[13], totals[14]) == (112, 127)
    assert sum(totals.values()) == 3233
    cross, = [i for i in request.editions if i.source.schedule.main[0].week.season_index == 1]
    assert request.publication_for(cross).ordinal == 51


def test_dense_schedule_rejects_an_orphan_site():
    _, request, _ = campaign()
    retained = tuple(i for i in request.editions if not i.profile.joint_entry
                     or i.profile.joint_entry.group_id != "sites-9" or i.source.edition_id.endswith("-gold"))
    with pytest.raises(ValueError, match="JOINT_ENTRY_DISTINCT_SITES"):
        preflight(request.model_copy(update={"editions": retained}))


def test_dense_checkpoint_cannot_relabel_source_week_or_match_ids():
    from tests.support.dense_w52_stage import SCHEMA, check_parent

    planned = {1: 1, 2: 1, 6: 1}
    record = dict(schema=SCHEMA, source="pinned", week=8, saved_root="root", tour_fingerprint="tour",
                  matches=["a", "b", "c"])
    check_parent(record, "pinned", planned, 11)
    check_parent(record, "pinned", planned, 8)
    for changes in (dict(week=7), dict(week=8.0), dict(week=13), dict(source="other"),
                    dict(schema="other"), dict(matches=["a", "a", "c"]), dict(matches=["a"]),
                    dict(saved_root=None), dict(tour_fingerprint=None)):
        with pytest.raises(ValueError):
            check_parent(dict(record, **changes), "pinned", planned, 11)
    crossed = dict(record, week=53)
    with pytest.raises(ValueError, match="prior-season Entry"):
        check_parent(crossed, "pinned", planned, 58)
    check_parent(dict(crossed, prior_entry="S1-W52"), "pinned", planned, 58)


def test_checkpoint_frame_must_match_owner_week_and_calendar():
    from types import SimpleNamespace

    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from tests.api.test_gen2_ordinary_template_package import CLOCK
    from tests.support.ordinary_campaign_stage import _check_saved_boundary

    career = SimpleNamespace(run="run", source="owner")
    record = dict(week=53, opening=dict(calendar=CLOCK.to_metadata()))
    position = RunWeekPosition(calendar=CLOCK, season_index=1, week=1)
    frame = dict(week=position.model_dump(mode="json"), run_id="run", branch_id="owner")
    _check_saved_boundary(career, record, frame)
    for wrong_frame in (dict(frame, branch_id="other"), dict(frame, run_id="foreign")):
        with pytest.raises(ValueError, match="Saved Run boundary"):
            _check_saved_boundary(career, record, wrong_frame)
    for wrong_record in (dict(record, week=1), dict(record, opening=dict(calendar={}))):
        with pytest.raises(ValueError, match="Saved Run boundary"):
            _check_saved_boundary(career, wrong_record, frame)
