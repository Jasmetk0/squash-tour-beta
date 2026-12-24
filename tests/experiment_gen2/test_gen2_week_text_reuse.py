"""One transition week is encoded once for its fingerprint and staged from the same bytes."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, digest_text

FLAG = "SQUASH_GEN2_WEEK_TEXT_REUSE"
pytestmark = pytest.mark.pr_critical


class Runtime(L5Runtime):
    def __init__(self):
        self.encoded, self.staged = [], {}
        self._digests, self._slot_encoding, self._persist = {}, None, ({}, {})
        self.sink = SimpleNamespace(put_blob=lambda text, digest: self.staged.update({digest: text}))

    def _canonical_text(self, obj):
        self.encoded.append(obj)
        return obj.schema_version


def week(text="b"):
    return CalendarNativeSportingWeek.model_construct(schema_version=text)


@pytest.fixture
def rt(monkeypatch):
    monkeypatch.setenv(FLAG, "1")
    return Runtime()


def test_same_week_is_staged_from_its_fingerprinted_text_once(rt):
    event = week()
    text = rt._event_text(event)
    assert rt.digest_of(event, put=True) == digest_text(text)
    assert rt.staged == {digest_text(text): text}
    assert rt.encoded == [event] and rt._week_text is None
    # Acceptance fingerprints the accepted week from fresh content, not from the hand-over.
    object.__setattr__(event, "schema_version", "changed")
    assert rt._event_text(event) == "changed" and len(rt.encoded) == 2


def test_equal_but_foreign_week_is_encoded_and_does_not_consume_the_text(rt):
    event, copy = week(), week()
    rt._event_text(event)
    rt.digest_of(copy, put=True)
    assert rt.encoded == [event, copy] and rt._week_text[0] is event
    rt.digest_of(event, put=True)
    assert len(rt.encoded) == 2 and rt._week_text is None


def test_only_the_last_week_is_held_and_head_reload_drops_it(rt):
    first, second = week("1"), week("2")
    rt._event_text(first)
    rt._event_text(second)
    assert rt._week_text == (second, "2")
    rt._discard_retained_terminal_projections()
    assert rt._week_text is None
    rt.digest_of(second, put=True)
    assert len(rt.encoded) == 3


@pytest.mark.parametrize("change", ["flag", "reading", "slot", "type"])
def test_other_paths_keep_the_original_encoding(rt, monkeypatch, change):
    event = week()
    if change == "flag":
        monkeypatch.setenv(FLAG, "0")
    elif change == "reading":
        rt._persist = None
    elif change == "slot":
        rt._slot_encoding = SimpleNamespace(note_checkpoint=lambda *_: None)
    else:
        event = SimpleNamespace(schema_version="b")
    rt._event_text(event)
    assert rt._week_text is None
    rt.digest_of(event, put=True)
    assert len(rt.encoded) == 2
