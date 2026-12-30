"""The schedule of the next slot is answered again for the very same frozen objects only."""

from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.schedule_reuse import ScheduleReuse

pytestmark = pytest.mark.pr_critical


class _Same:
    """Equal to every other one: only the identity tells them apart."""

    def __eq__(self, other):
        return isinstance(other, _Same)

    __hash__ = object.__hash__


def _counting(answers):
    asked = []

    def compute(*args, **kwargs):
        asked.append(args)
        return answers[len(asked) - 1]
    return compute, asked


def test_equal_but_other_objects_are_computed_again():
    reuse, (compute, asked) = ScheduleReuse(), _counting(["first", "second", "third", "fourth"])
    state, checkpoint = _Same(), _Same()
    assert [reuse.next_schedule(compute, state, checkpoint) for _ in range(3)] == ["first"] * 3
    assert reuse.next_schedule(compute, _Same(), checkpoint) == "second"
    assert reuse.next_schedule(compute, state, checkpoint) == "third"  # only the last answer is held
    assert reuse.next_schedule(compute, state, _Same()) == "fourth" and len(asked) == 4


def test_a_qualification_is_asked_again_for_another_history_authority_or_week():
    reuse, (compute, asked) = ScheduleReuse(), _counting([True, False, True, False])
    authority, slots = _Same(), (_Same(),)
    for _ in range(2):
        assert reuse.qualification_complete(compute, authority, slots, current=3) is True
        assert reuse.qualification_complete(compute, _KEPT, slots, current=3) is (len(asked) != 2)
    assert reuse.qualification_complete(compute, authority, slots, current=4) is True
    assert reuse.qualification_complete(compute, authority, (*slots, _Same()), current=4) is False
    assert len(asked) == 4 and len(reuse.qualified) == 1


_KEPT = _Same()


def test_nothing_is_held_that_the_runtime_has_let_go():
    reuse, state = ScheduleReuse(), _Same()
    window, later = SimpleNamespace(events=(_Same(),)), SimpleNamespace(events=())

    def ask():
        reuse.next_schedule(lambda *_: "answer", state, window)
        reuse.qualification_complete(lambda *_, **__: True, state, window.events, current=1)

    ask()
    reuse.prune(state, window)
    assert reuse.schedule and reuse.qualified
    reuse.prune(state, later)  # the week was closed and nobody asks about the new one
    assert (reuse.schedule, reuse.history, reuse.qualified) == (None, None, {})
    ask()
    reuse.prune(_Same(), window)
    assert reuse.schedule is None and reuse.qualified


def test_a_refusal_is_not_kept():
    reuse, state = ScheduleReuse(), _Same()

    def refuse(*_):
        raise ValueError("refused")

    for _ in range(2):
        with pytest.raises(ValueError, match="refused"):
            reuse.next_schedule(refuse, state, state)
    assert reuse.next_schedule(lambda *_: "answer", state, state) == "answer"


def test_verify_computes_every_answer_again_and_refuses_a_difference():
    reuse, (compute, asked) = ScheduleReuse(verify=True), _counting(["same", "same", "other"])
    state = _Same()
    assert reuse.next_schedule(compute, state, state) == reuse.next_schedule(compute, state, state) == "same"
    with pytest.raises(G2IntegrityError):
        reuse.next_schedule(compute, state, state)
    assert len(asked) == 3
