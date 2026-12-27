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
