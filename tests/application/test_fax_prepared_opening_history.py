"""Pure prestart selection must precede and never replace the stock CAS writes."""

from collections import Counter
from types import SimpleNamespace

import pytest

from beta_engine.application import fax_opening_service as opening
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    PreparedOpeningHistory,
)


@pytest.mark.parametrize("mode", ["ok", "rejected_source", "stale_second_timing"])
def test_history_preparation_precedes_ordered_timing_confirmations(monkeypatch, mode):
    seen = []
    repo, world, life, raw_doc = (object() for _ in range(4))
    pack = SimpleNamespace(package_versions=("World", "Calendar"))
    pub = SimpleNamespace(fingerprint="published", rows=[1, 2])
    timings = (("z", object()), ("a", object()))  # not lexical order
    counts = Counter({("a", "main"): 7, ("z", "main"): 2})
    prepared = PreparedOpeningHistory(raw_doc, {"z": pub, "a": pub}, counts, timings)
    service = opening.FaxOpeningService(repo, lambda _: "command")
    scope = {"run_id": "run", "branch_id": "branch"}
    tuning = object()
    monkeypatch.setattr(opening, "load_entry_tuning_config", lambda: tuning)

    def load(owner, saved):
        assert (owner, saved) == (scope, "head")
        seen.append("read")
        return None, pack, world, life

    def prepare(w, l, p, t, *, following):
        assert (w, l, p, t, following) == (world, life, pack, tuning, None)
        seen.append("prepare")
        if mode == "rejected_source":
            raise ValueError("Missing reviewed source")
        return prepared

    def install(owner, head, doc, packs):
        assert (owner, head, doc, packs) == (scope, "head", raw_doc, pack)
        seen.append("install")
        return 2

    class TimingWriter:
        def __init__(self, _):
            pass

        def preview(self, **args):
            index = 0 if args["event_id"] == "z" else 1
            eid, timing = timings[index]
            assert args == dict(**scope, event_id=eid, package_id=CALENDAR, timing=timing)
            seen.append("preview " + eid)
            version = 9 if mode == "stale_second_timing" and index == 1 else 2 + index
            return {"draft_version": version, "preview_fingerprint": eid}

        def confirm(self, **args):
            eid = args["event_id"]
            assert eid == args["expected_preview_fingerprint"]
            seen.append("confirm " + eid)
            return {"draft_version": 3 if eid == "z" else 4}

    def save(owner, version):
        assert (owner, version) == (scope, 4)
        seen.append("save")
        return SimpleNamespace(revision_id="confirmed")

    monkeypatch.setattr(service, "_load", load)
    monkeypatch.setattr(service, "_install", install)
    monkeypatch.setattr(service, "_save", save)
    monkeypatch.setattr(opening, "prepare_opening_history", prepare)
    monkeypatch.setattr(opening, "RunEditionEntryTimingService", TimingWriter)
    attempt = dict(**scope, expected_revision_id="head")
    if mode == "rejected_source":
        with pytest.raises(ValueError, match="Missing reviewed source"):
            service.history(**attempt)
        assert seen == ["read", "prepare"]
        return
    steps = ["read", "prepare", "install", "preview z", "confirm z", "preview a"]
    if mode == "stale_second_timing":
        with pytest.raises(ValueError, match="Stale timing draft"):
            service.history(**attempt)
        assert seen == steps
        return
    result = service.history(**attempt)
    assert result == {"saved_revision_id": "confirmed", "publication": "published", "ranked": 2,
                      "publications": {"z": "published", "a": "published"},
                      "applications": {"a:main": 7, "z:main": 2}}
    assert seen == [*steps, "confirm a", "save"]
