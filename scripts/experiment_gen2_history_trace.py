#!/usr/bin/env python
"""EXPERIMENT (Phase 8): which closed history do the production commands read?

Runs the ordinary ``l2-drive`` driver under L4 and, while it runs, records
every Python-level attribute read of a CLOSED history element by production
code: receipts written before the current week, Editions of earlier weeks,
every Official ranking and transition except the last, and checkpoint events
of earlier weeks. Pydantic's Rust serializer does not go through
``__getattribute__``, so whole-value hashing/encoding is not counted: L5
replaces those with segment fingerprints.

Output: one JSON object (stderr-free) with the read sites aggregated by
(kind, attribute, caller). Discovery tool only; it changes no value.
"""
import collections
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

import importlib  # noqa: E402

importlib.import_module("beta_engine.application.calendar_tour_service")
from beta_engine.domain.tournaments import calendar_global_slots as gs  # noqa: E402
from beta_engine.domain.tournaments import calendar_tour as ct  # noqa: E402
from beta_engine.experiment_gen2 import runtime_l4 as l4  # noqa: E402

CLOSED = {}          # id(obj) -> (kind, obj)
SITES = collections.Counter()
SKIP = ("/experiment_gen2/", "/pydantic", "/scripts/experiment_gen2", "functools", "/typing.py")
_active = [True]


def _caller():
    for frame, line in traceback.walk_stack(sys._getframe(2)):
        name = frame.f_code.co_filename
        if not any(s in name for s in SKIP):
            return f"{os.path.relpath(name, os.path.join(HERE, '..'))}:{frame.f_code.co_name}:{line}"
    return "<runtime>"


def _install(cls):
    base = cls.__getattribute__

    def getattribute(self, name, _base=base):
        hit = CLOSED.get(id(self))
        if hit is not None and hit[1] is self and _active[0] and not name.startswith("__"):
            _active[0] = False
            try:
                SITES[(hit[0], name, _caller())] += 1
            finally:
                _active[0] = True
        return _base(self, name)
    cls.__getattribute__ = getattribute


def _mark(rt):
    CLOSED.clear()
    state, cp = rt.state, rt.cp
    week = state.week.ordinal
    last_transition = max((i for i, r in enumerate(state.receipts)
                           if r.request["command"]["action"] in {"transition", "season-transition"}), default=-1)
    for r in state.receipts[:last_transition]:
        CLOSED[id(r)] = ("receipt", r)
    for e in state.editions:
        if e.edition.week.ordinal < week:
            CLOSED[id(e)] = ("edition", e)
    for x in state.rankings[:-1]:
        CLOSED[id(x)] = ("ranking", x)
    for x in state.transitions[:-1]:
        CLOSED[id(x)] = ("transition", x)
    for ev in cp.events:
        w = getattr(getattr(ev, "week", None), "ordinal", None)
        if w is not None and w < week:
            CLOSED[id(ev)] = (type(ev).__name__, ev)
            for a in getattr(ev, "authorities", ()):
                CLOSED.setdefault(id(a), ("slot_authority", a))


for cls in (ct.CalendarTourReceipt, ct.CalendarEditionAuthority, ct.CalendarOfficialRankingSnapshot,
            ct.CalendarTourTransition, gs.GlobalSlot):
    _install(cls)
for name in ("CalendarNativeSportingWeek", "CalendarFollowupKnockout"):
    cls = getattr(gs, name, None)
    if cls is not None:
        _install(cls)

R = l4.L4Runtime
_load, _accept = R._load_head, R._accept


def load_head(self, *a, **k):
    _active[0] = False
    try:
        return _load(self, *a, **k)
    finally:
        _mark(self)
        _active[0] = True


def accept(self, *a, **k):
    out = _accept(self, *a, **k)
    _mark(self)
    return out


R._load_head, R._accept = load_head, accept

import experiment_gen2_season as season  # noqa: E402

out_path = os.environ["TRACE_OUT"]
try:
    season.main()
finally:
    rows = [{"kind": k, "attr": a, "site": s, "n": n} for (k, a, s), n in SITES.most_common()]
    with open(out_path, "w") as fh:
        json.dump(rows, fh, indent=1)
