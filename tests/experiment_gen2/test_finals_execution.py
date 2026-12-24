"""Exercise the W61 confirmation boundary with real WAL transactions and a counted planner."""

from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.fax_finals_entry import FinalsEntry
from beta_engine.experiment_gen2.finals_execution import confirming
from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def execution(tmp_path, monkeypatch):
    calls = []

    def prepare(service, session, ctx, state, authority, command, **kwargs):
        calls.append(command)
        return state, {"entry": {"checked": True}}

    monkeypatch.setattr(FinalsEntry, "_apply", prepare)
    with closing(L5Store(tmp_path / "finals.db", create=True)) as store:
        root = store.put_revision(dict(format=HEADER_L5, run_id="run", branch_id="branch",
                                       revision_id="head", sequence=1))
        store.move_branch("run", "branch", "head", root)
        rt = SimpleNamespace(
            store=store, state=object(), run_id="run", branch_id="branch", pointer_id="branch",
            head_id="head", head_root=root, draft_version=0, cp_fp="cp", tour_fingerprint="tour",
            _finals_execution=None, pending=[], draft_link=GENESIS, _replay=False,
            _require_adopted=lambda: None,
        )
        rt._check_head = lambda: L5Runtime._check_head(rt)
        yield rt, calls


def prepare(rt):
    args = (None, None, rt.state, None, object())
    _, impact = rt._finals_execution._apply(*args, persist=False)
    return args, (impact, None)


def test_one_planning_pass_per_execute(execution):
    rt, calls = execution
    for i in range(2):
        with confirming(rt):
            args, candidate = prepare(rt)
            apply = rt._finals_execution._apply
            assert apply(*args, transition_candidate=candidate) == (rt.state, candidate[0])
            assert len(calls) == i + 1
            with pytest.raises(G2ConflictError, match="Missing"):
                apply(*args, transition_candidate=candidate)
        assert rt._finals_execution is None


@pytest.mark.parametrize("damage", ["state", "command", "nested", "copy", "pointer", "draft", "revision"])
def test_confirmation_rejects_replaced_source_and_mutation(execution, damage):
    rt, _ = execution
    with confirming(rt):
        args, candidate = prepare(rt)
        if damage == "state":
            rt.state = object()
        elif damage == "command":
            args = (*args[:-1], object())
        elif damage == "copy":
            candidate = dict(candidate[0]), None
        elif damage == "nested":
            candidate[0]["entry"]["checked"] = False
        elif damage == "pointer":
            rt.pointer_id = "other"
        elif damage == "revision":
            rt.head_id = "revision"
        else:
            rt.draft_version += 1
        with pytest.raises((G2ConflictError, ValueError)):
            rt._finals_execution._apply(*args, transition_candidate=candidate)


@pytest.mark.parametrize("after_apply", [True, False])
def test_concurrent_writer_at_unchanged_head(execution, after_apply):
    rt, _ = execution
    with confirming(rt):
        args, candidate = prepare(rt)
        if after_apply:
            rt._finals_execution._apply(*args, transition_candidate=candidate)
        with closing(L5Store(rt.store.path)) as writer:
            writer.put_blob("other")
        with pytest.raises(G2ConflictError, match="History changed"):
            if after_apply:
                L5Runtime._journal(rt, {}, {})
            else:
                rt._finals_execution._apply(*args, transition_candidate=candidate)
        assert not rt.store.db.in_transaction
        assert rt.store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)


def test_rollback_drops_prepared_evidence(execution, monkeypatch):
    rt, calls = execution
    monkeypatch.setenv("G2_FAULT", "draft_before_commit")
    with pytest.raises(RuntimeError, match="draft_before_commit"), confirming(rt):
        args, candidate = prepare(rt)
        rt._finals_execution._apply(*args, transition_candidate=candidate)
        L5Runtime._journal(rt, {}, {})
    assert rt._finals_execution is None and rt.draft_link == GENESIS
    monkeypatch.delenv("G2_FAULT")
    with confirming(rt):
        args, candidate = prepare(rt)
        rt._finals_execution._apply(*args, transition_candidate=candidate)
        L5Runtime._journal(rt, {}, {})
    assert len(calls) == 2 and rt.store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)


def test_local_rollback_cannot_revalidate_old_preparation(execution):
    rt, _ = execution
    with confirming(rt):
        args, candidate = prepare(rt)
        rt.store.db.execute("BEGIN")
        rt.store.put_blob("temporary")
        rt.store.db.rollback()
        with pytest.raises(G2ConflictError, match="History changed"):
            rt._finals_execution._apply(*args, transition_candidate=candidate)
