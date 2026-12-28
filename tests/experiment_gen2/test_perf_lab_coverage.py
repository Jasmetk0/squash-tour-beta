"""Incomplete metadata must never be treated as a cheaper benchmark."""

from types import SimpleNamespace as Record

import pytest

from tools.bench_fax_endurance import _count_new_rallies


def played(mid):
    result = Record(
        match_id=mid,
        rally_log=Record(match_id=mid, events=[1], total_rallies=1),
        timeline_log=Record(match_id=mid, events=[1, 2], total_timeline_events=2, rally_event_count=1),
        stamina_log=Record(match_id=mid, transitions=[1, 2], total_transitions=2),
    )
    return Record(match_id=mid, result=result)


def runtime(*matches):
    return Record(cp=Record(events=(), competition_root=Record(played_continuations=matches)))


def test_counters_reject_partial_and_repeated_slots():
    seen = {"prior"}
    rt = runtime(played("prior"), played("a"))
    with pytest.raises(ValueError, match="Missing"):
        _count_new_rallies(rt, seen, {"a", "b"})
    assert seen == {"prior"}
    assert _count_new_rallies(rt, seen, {"a"}) == 1
    with pytest.raises(ValueError, match="Repeated"):
        _count_new_rallies(rt, seen, {"a"})


@pytest.mark.parametrize("stream", ["rally_log", "timeline_log", "stamina_log"])
def test_logs_belong_to_each_played_match(stream):
    match = played("b")
    rt = runtime(played("a"), match)
    getattr(match.result, stream).match_id = "a"
    with pytest.raises(ValueError, match="owner mismatch"):
        _count_new_rallies(rt, set(), {"a", "b"})
    setattr(match.result, stream, None)
    with pytest.raises(ValueError, match="Missing"):
        _count_new_rallies(rt, set(), {"a", "b"})
