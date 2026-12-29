"""Grouped Finals reads keep all accepted matches and the complete slot invariants."""

import json
import os
import subprocess
import sys
from contextlib import closing
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, sentinel

import pytest

from beta_engine.experiment_gen2 import history_lookup as h
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


@pytest.mark.parametrize("sizes", [(3,) * 14, (200, 5, 1, 2, 1, 1), (12, 4, 200, 2, 8, 30)])
def test_partition_loses_only_the_outer_commas(sizes):
    rows = [{"audit_reason": 'ř🦊},{"audit_reason":' + "z" * size, "i": i} for i, size in enumerate(sizes)]
    text = _compact({"accepted": rows, "authorities": [], "number": 4})
    cuts, end = h._slot_parts(text)
    assert 2 <= len(cuts) - 1 <= 4
    pieces = [text[a:b - 1] for a, b in pairwise(cuts)]
    assert h._ACCEPTED + ",".join(pieces) + text[end:] == text
    assert [r for p in pieces for r in json.loads("[" + p + "]")] == rows


@pytest.mark.parametrize("attr", ["partial", "none", "verify", "direct", "verify-direct", "pool", "small", "bytes"])
def test_only_large_complete_events_in_a_clean_local_fact_read_are_eligible(attr, monkeypatch):
    monkeypatch.setattr(h, "_LARGE_SLOT_MIN", 8)
    rt = SimpleNamespace(store=SimpleNamespace(load_readers=object() if attr == "pool" else None))
    facts = None if attr == "none" else SimpleNamespace(verify=attr == "verify")
    direct = {"direct": "1", "verify-direct": "verify"}.get(attr)
    text = {"small": "a" * 7, "bytes": b"x" * 8}.get(attr, "a" * 8)
    with patch.object(h, "_accepted", return_value=sentinel.fallback) as ordinary, patch.object(h, "_large_slot") as trial:
        assert h._grouped_accepted(rt, text, sentinel.model, facts, attr != "partial", direct) is sentinel.fallback
        ordinary.assert_called_once_with(rt, text, sentinel.model)
        trial.assert_not_called()


def test_keep_the_real_validators_on_the_only_field_replaced():
    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    # A new field constraint, validator or different model must prompt a review.
    field = GlobalSlot.model_fields["accepted"]
    assert field.annotation == tuple[CalendarContinuationMatch, ...] and not field.metadata
    hooks = GlobalSlot.__pydantic_decorators__
    assert list(hooks.model_validators) == ["canonical_evidence"]
    assert hooks.model_validators["canonical_evidence"].info.mode == "after"
    assert not hooks.validators and not hooks.root_validators
    assert all(v.info.fields == ("players",) for v in hooks.field_validators.values())


def test_complete_real_slot_and_corruptions(tmp_path):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    base = _migrate(tmp_path)
    env = {**os.environ, "SQUASH_GEN2_CPP_CANONICAL": "off", "SQUASH_GEN2_ARCHIVE_FACTS": "1"}
    subprocess.run([sys.executable, str(Path(__file__).resolve()), str(base)], check=True, env=env, timeout=180)


def _small_mutations(text):
    data = json.loads(text)
    rows = data["accepted"]
    yield _compact({**data, "accepted": [*rows, rows[0]]})
    yield _compact({**data, "accepted": rows[::-1]})
    for key in ("source_checkpoint_fingerprint", "branch_id"):
        yield _compact({**data, key: "foreign"})
    for log, name in (("rally_log", "events"), ("timeline_log", "events"), ("stamina_log", "transitions")):
        changed = json.loads(text)
        changed["accepted"][-1]["result"][log][name] = []
        yield _compact(changed)
    for name in ('"accepted"', r'"accep\u0074ed"'):
        yield text[:-1] + "," + name + ":[]}"
        yield text.replace('},{"audit_reason":', "}]," + name + ':[{"audit_reason":', 1)
    yield text.replace('},{"audit_reason":', '}],[{"audit_reason":', 1)
    yield text + "[]"
    yield text[:-1]


def _exercise(rt, text):
    from pydantic import ValidationError

    from beta_engine.domain.players.calendar_continuation_match import (
        observe_validated_results,
    )
    from beta_engine.experiment_gen2.archive_facts import archive_facts
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    ref = h.decode_event(text, _event_model)
    ids = [m.match_id for m in ref.accepted]
    assert len(ids) >= 3
    assert h._large_slot(text, sentinel.model) is None
    facts = archive_facts(rt)
    assert facts is not None and not facts.verify

    def read(raw):
        return h._grouped_accepted(rt, raw, _event_model, facts, True, None)

    with patch.object(h, "_LARGE_SLOT_MIN", 1):
        with patch.object(h, "_accepted", side_effect=AssertionError):
            assert read(text) == ref.accepted
        slot = h._large_slot(text, _event_model)
        assert slot == ref
        assert slot.model_dump_json(exclude_unset=True) == ref.model_dump_json(exclude_unset=True)
        for match in slot.accepted:
            result = match.result
            assert match.sealed_bytes is None and result.rally_log.events
            assert result.timeline_log.events and result.stamina_log.transitions
        other = SimpleNamespace(store=rt.store, run_id="foreign", branch_id=rt.branch_id)
        with pytest.raises(G2IntegrityError, match="another Run or Branch"):
            h._grouped_accepted(other, text, _event_model, facts, True, None)
        calls = []
        with observe_validated_results(lambda result: calls.append(result.match_id)):
            assert read(text) == ref.accepted
        assert calls == ids
        for bad in _small_mutations(text):
            assert h._large_slot(bad, _event_model) is None
            try:
                accepted = h._accepted(rt, bad, _event_model)
            except ValidationError as error:
                with pytest.raises(ValidationError) as original:
                    read(bad)
                assert original.value.json(include_input=False) == error.json(include_input=False)
            else:
                # Duplicate keys can be accepted by the original JSON decoder.
                assert read(bad) == accepted


def _main(path):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _execute

    with closing(L5Store(path, run_id="run")) as store, closing(L5Runtime.open(store, "run", "branch")) as rt:
        _execute(rt, "first")
        rt.save("slot")
        digest = rt.windows["cp.events"].digests[-1]
        _exercise(rt, store.get_blob(digest))


if __name__ == "__main__":
    _main(Path(sys.argv[1]))
