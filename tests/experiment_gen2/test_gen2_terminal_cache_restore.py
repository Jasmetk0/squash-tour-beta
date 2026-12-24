"""Head reload cuts the retained terminal-projection epoch, even on failure."""
from types import SimpleNamespace
import pytest
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


def test_reload_invalidation_preserves_unrelated_memo_lifetimes():
    terminal = ("canonical_slot_result", (1, 2), (None,))
    other = ("other", (3,), ())
    value = object()
    memo = {terminal: object(), other: value}
    projections = {"fingerprints": {1: object()}}
    identity = {4: object()}
    rt = SimpleNamespace(_persist=(projections, {"composite": memo, "identity": identity}))
    L5Runtime._discard_retained_terminal_projections(rt)
    assert memo == {other: value}
    assert rt._persist[0] is projections and rt._persist[1]["identity"] is identity
    L5Runtime._discard_retained_terminal_projections(rt)
    assert memo == {other: value}


@pytest.mark.parametrize("persist", [None, ({}, {}), ({}, {"composite": {}})])
def test_empty_cache_invalidation_is_harmless(persist):
    rt = SimpleNamespace(_persist=persist)
    L5Runtime._discard_retained_terminal_projections(rt)
    assert rt._persist is persist


def test_invalidation_precedes_head_lookup_and_is_fail_closed():
    terminal = ("canonical_slot_result", (1,), (None,))
    memo = {terminal: object()}
    def absent(*args):
        assert not memo
        raise RuntimeError("fixture failed head lookup")
    rt = object.__new__(L5Runtime)
    rt._persist = ({}, {"composite": memo})
    rt.store = SimpleNamespace(branch_head=absent)
    rt.run_id, rt.pointer_id = "run", "branch"
    with pytest.raises(RuntimeError, match="fixture failed head lookup"):
        rt._load_head(semantic=True)
    assert not memo
    with pytest.raises(G2ConflictError, match="reopen the career"):
        rt._check_head()
