"""Count physical match logs on the inspected Saved head, independently of Replay.

Decode one authenticated checkpoint event at a time. Project only identities and
cardinalities here. The physical checkpoint audit and full semantic Replay remain
mandatory, even when every projected count agrees.
"""

from dataclasses import dataclass, field
from itertools import chain

from pydantic import BaseModel, Field


class _Row(BaseModel):
    """Skip nested sporting detail in this counting pass only."""


class _Rallies(BaseModel):
    match_id: str
    total_rallies: int
    events: list[_Row]


class _Timeline(BaseModel):
    match_id: str
    total_timeline_events: int
    rally_event_count: int
    events: list[_Row]


class _Stamina(BaseModel):
    match_id: str
    total_transitions: int
    transitions: list[_Row]


class _Result(BaseModel):
    match_id: str
    rally_log: _Rallies
    timeline_log: _Timeline
    stamina_log: _Stamina


class _Played(BaseModel):
    match_id: str = Field(min_length=1)
    result: _Result


class _Event(BaseModel):
    schema_version: str
    accepted: tuple[_Played, ...] = ()
    matches: tuple[_Played, ...] = ()


def _records(raw):
    from beta_engine.experiment_gen2.runtime_l5 import (
        GLOBAL_SLOT_SCHEMAS,
        NATIVE_WEEK_SCHEMA,
    )

    event = _Event.model_validate_json(raw, strict=True)
    schema = event.schema_version
    layouts = dict.fromkeys(GLOBAL_SLOT_SCHEMAS, frozenset({"accepted"}))
    layouts[NATIVE_WEEK_SCHEMA] = frozenset()
    if schema.startswith("calendar_followup_knockout."):
        layouts[schema] = frozenset({"matches"})

    message = f"Unexpected checkpoint event: {schema}"
    allowed = layouts.get(schema)
    if allowed is None:
        raise ValueError(message)
    collections = {"accepted": event.accepted, "matches": event.matches}
    populated = {name for name, values in collections.items() if values}
    if populated - allowed:
        raise ValueError(message)
    return event.accepted + event.matches


def _owned_result(match):
    result = match.result
    records = (result, result.rally_log, result.timeline_log, result.stamina_log)
    if any(record.match_id != match.match_id for record in records):
        raise ValueError("Saved match log owner mismatch")
    return result


def _counts(match):
    result = _owned_result(match)
    log, timeline, stamina = result.rally_log, result.timeline_log, result.stamina_log
    rallies, moments = len(log.events), len(timeline.events)
    if not 0 < rallies == log.total_rallies == timeline.rally_event_count:
        raise ValueError("Empty or inconsistent Saved rally log")
    if not rallies <= moments == timeline.total_timeline_events:
        raise ValueError("Inconsistent Saved timeline")
    if not moments == len(stamina.transitions) == stamina.total_transitions:
        raise ValueError("Inconsistent Saved stamina log")
    return rallies, moments


@dataclass
class _Inventory:
    match_ids: set[str] = field(default_factory=set)
    rallies: int = 0
    timeline_events: int = 0
    events: int = 0

    def add_event(self, raw):
        for match in _records(raw):
            if match.match_id in self.match_ids:
                raise ValueError("Duplicate Saved match ID")
            rallies, moments = _counts(match)
            self.match_ids.add(match.match_id)
            self.rallies += rallies
            self.timeline_events += moments
        self.events += 1


def _checkpoint_window(store, run, report):
    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.l5store import ClosedSeq

    header = store.read_header(run, report["head"], report["root"])
    summary = store.get_json(header["summary"])
    closed = summary["closed"]["cp.events"]
    seq = ClosedSeq("cp.events", closed["base"], closed["pages"], closed["tail"])
    part = store.get_json(header["components"][CP_KEY])["seqs"]["cp.events"]
    if seq.base != part["base"] or seq.root != part["closed_root"]:
        raise ValueError("Unexpected checkpoint boundary during match count")
    return seq, part


def inspect_checkpoint_logs(store, run, report, *, expected_matches, required_ids=()):
    """Cross-check a Saved checkpoint against an independently reported total."""
    seq, part = _checkpoint_window(store, run, report)
    inventory = _Inventory()
    for digest in chain(seq.element_digests(store), part["window"]):
        inventory.add_event(store.get_utf8_bytes(digest))

    if not inventory.events == report["checkpoint"]["events"] == part["count"]:
        raise ValueError("Saved event count differs from checkpoint")
    matches = len(inventory.match_ids)
    if not inventory.match_ids.issuperset(required_ids) or matches != expected_matches:
        raise ValueError("Saved match logs differ from the portfolio")
    return {
        "matches": matches, "rallies": inventory.rallies,
        "timeline_events": inventory.timeline_events, "stamina_transitions": inventory.timeline_events,
    }


def inspect_logs(store, run, report):
    finals = report["finals"]
    ids = finals["played_match_ids"] if finals else []
    return inspect_checkpoint_logs(
        store, run, report, expected_matches=report["ordinary"][2] + len(ids), required_ids=ids,
    )
