import pytest
from tests.experiment_gen2.test_gen2_terminal_digest_reuse import *
from tests.experiment_gen2 import test_gen2_terminal_digest_reuse as t
def mk():
    m=inputs.TerminalDigests(deferred=True); v=event(row(11),row(9)); digest(m,v); return m,v
def test_transient():
    m,v=mk(); p=v.matches[1].points["Hráč"]; a=inputs
    p.append(1.0)
    with inputs.inspection_inputs(terminal_digests=m): stale=inputs.tournament_digest(v)
    assert stale!=full(v); p.pop(); m.settle(); print("transient accepted")
def test_second_settle():
    m,v=mk(); v.matches[1].points["Hráč"].append(1.0)
    with pytest.raises(ValueError): m.settle()
    m.settle(); print("second settle passes")
def test_mode(monkeypatch):
    rt=L5Runtime.__new__(L5Runtime); rt._replay=rt._settles_matches=True
    rt._native_writer=SimpleNamespace(model=lambda v:None)
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE","1"); m=rt._terminal_digests(); v=event(row(11)); digest(m,v)
    v.matches[0].points["Hráč"].append(1.0)
    monkeypatch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE","verify"); rt._terminal_digests(); rt.settle_matches(); print("mode switch loses it")
