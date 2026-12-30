"""The last Saved Entry decision is decoded once, but found and authenticated for every overview."""

from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import closed_seasons, history_lookup
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError

pytestmark = pytest.mark.pr_critical


def _row(command, content="a"):
    return SimpleNamespace(command_id=command, content=content,
                           result={"entry": {"portfolio": "package", "content": content}})


class _Runtime:
    """A Saved window and an archive of receipts, each row named by its content."""

    def __init__(self, window=(), archive=()):
        self.signed = SimpleNamespace(receipts=tuple(window))
        self.archive = {row.command_id: row for row in archive}
        self.world = SimpleNamespace(entry_result_format="v2")

    def digest_of(self, row):
        return "digest:" + row.content

    def history_receipt_row(self, command):
        row = self.archive.get(command)
        return (None, None) if row is None else (self.digest_of(row), row)


@pytest.fixture
def decoded(monkeypatch):
    monkeypatch.setenv(closed_seasons.FLAG, "1")
    decoded = []

    def read_result(rt, entry):
        decoded.append(entry["content"])
        return object()

    def reread(rt, command, digest):
        row = rt.archive.get(command)
        return row is not None and rt.digest_of(row) == digest

    monkeypatch.setattr(portfolio.entry_evidence, "read_result", read_result)
    monkeypatch.setattr(history_lookup, "reread_receipt", reread)
    return decoded


def _show(rt, command="decide", fingerprint="package"):
    return portfolio._shown_decision(rt, SimpleNamespace(fingerprint="package"), command, fingerprint)


def test_the_same_decision_is_decoded_once_also_after_it_moves_to_the_archive(decoded):
    rt = _Runtime(window=[_row("decide")])
    first = _show(rt)
    assert _show(rt)[1] is first[1]
    rt.archive, rt.signed.receipts = {"decide": rt.signed.receipts[0]}, ()
    assert _show(rt)[1] is first[1] and _show(rt)[0] is first[0]
    assert decoded == ["a"]


@pytest.mark.parametrize("archived", (False, True))
def test_another_content_command_or_missing_row_is_never_answered_from_the_kept_one(decoded, archived):
    def runtime(*rows):
        return {"archive": rows} if archived else {"window": rows}

    rt = _Runtime(**runtime(_row("decide"), _row("later", "b")))
    first = _show(rt)
    assert _show(rt, "later")[1] is not first[1]
    _show(rt)
    changed = _Runtime(**runtime(_row("decide", "c")))
    changed.shown_decision = rt.shown_decision
    assert _show(changed)[0]["content"] == "c"
    missing = _Runtime()
    missing.shown_decision = rt.shown_decision
    with pytest.raises(G2IntegrityError):
        _show(missing)
    assert decoded == ["a", "b", "a", "c"]


def test_a_decision_of_another_package_is_refused(decoded):
    rt = _Runtime(window=[_row("decide")])
    _show(rt)
    with pytest.raises(G2IntegrityError):
        _show(rt, fingerprint="other")


@pytest.mark.parametrize("case", ("switched off", "first result format"))
def test_nothing_is_kept_without_the_switch_or_for_the_long_first_format(decoded, monkeypatch, case):
    rt = _Runtime(window=[_row("decide")])
    if case == "switched off":
        monkeypatch.delenv(closed_seasons.FLAG)
    else:
        rt.world.entry_result_format = None
    _show(rt), _show(rt)
    assert decoded == ["a", "a"] and getattr(rt, "shown_decision", None) is None
