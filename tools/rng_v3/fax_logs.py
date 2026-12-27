"""Count physical match logs on the inspected Saved head, independently of Replay.

Decode one authenticated checkpoint event at a time. Project only identities and
cardinalities here. The physical checkpoint audit and full semantic Replay remain
mandatory, even when every projected count agrees.
"""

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
    from beta_engine.experiment_gen2.runtime_l5 import GLOBAL_SLOT_SCHEMAS, NATIVE_WEEK_SCHEMA

    event = _Event.model_validate_json(raw, strict=True)
    if event.schema_version in GLOBAL_SLOT_SCHEMAS and not event.matches:
        return event.accepted
    if event.schema_version == NATIVE_WEEK_SCHEMA and not (event.matches or event.accepted):
        return ()
    if event.schema_version.startswith("calendar_followup_knockout.") and not event.accepted:
        return event.matches
    raise ValueError(f"Unexpected checkpoint event: {event.schema_version}")


def _counts(match):
    result = match.result
    log, timeline, stamina = result.rally_log, result.timeline_log, result.stamina_log
    if any(item.match_id != match.match_id for item in (result, log, timeline, stamina)):
        raise ValueError("Saved match log owner mismatch")
    rallies = len(log.events)
    moments = len(timeline.events)
    if not rallies or rallies != log.total_rallies or timeline.rally_event_count != rallies:
        raise ValueError("Empty or inconsistent Saved rally log")
    if moments < rallies or moments != timeline.total_timeline_events:
        raise ValueError("Inconsistent Saved timeline")
    if len(stamina.transitions) != moments or stamina.total_transitions != moments:
        raise ValueError("Inconsistent Saved stamina log")
    return rallies, moments


def _accumulate(raw, seen):
    rallies = moments = 0
    for match in _records(raw):
        if match.match_id in seen:
            raise ValueError("Duplicate Saved match ID")
        seen.add(match.match_id)
        count, ticks = _counts(match)
        rallies += count
        moments += ticks
    return rallies, moments


def inspect_logs(store, run, report):
    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.l5store import ClosedSeq

    header = store.read_header(run, report["head"], report["root"])
    summary = store.get_json(header["summary"])
    closed = summary["closed"]["cp.events"]
    seq = ClosedSeq("cp.events", closed["base"], closed["pages"], closed["tail"])
    part = store.get_json(header["components"][CP_KEY])["seqs"]["cp.events"]
    if seq.base != part["base"] or seq.root != part["closed_root"]:
        raise ValueError("Unexpected checkpoint boundary during match count")
    seen = set()
    rallies = moments = events = 0
    for digest in chain(seq.element_digests(store), part["window"]):
        count, ticks = _accumulate(store.get_utf8_bytes(digest), seen)
        rallies += count
        moments += ticks
        events += 1
    if events != report["checkpoint"]["events"] or events != part["count"]:
        raise ValueError("Saved event count differs from checkpoint")
    finals = report["finals"]
    ids = finals["played_match_ids"] if finals else []
    if not seen.issuperset(ids) or len(seen) != report["ordinary"][2] + len(ids):
        raise ValueError("Saved match logs differ from the portfolio")
    return dict(matches=len(seen), rallies=rallies, timeline_events=moments, stamina_transitions=moments)
