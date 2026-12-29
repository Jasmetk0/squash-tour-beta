"""Opt-in simultaneous player choices. No field allocation or scheduling here."""
from collections import Counter, defaultdict
from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


class JointEntryChoice(FrozenInput):
    schema_version: Literal["synthetic_joint_entry.v1"]
    group_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,62}$")


def _timing(spec):
    dates = spec.dates()
    rounds = spec.round_schedule
    return (
        dates["main_open"].ordinal, dates["main_close"].ordinal,
        dates["qualification_close"].ordinal, dates["final_commitment"].ordinal,
        spec.decision_slots_per_week, rounds.qualification[0].week.ordinal, rounds.qualification[0].slot,
        rounds.main[0].week.ordinal, rounds.main[0].slot,
    )


def _joint_groups(editions):
    """Only explicit groups with coincident starts at distinct venues."""
    groups = defaultdict(list)
    for spec in editions:
        if plan := getattr(spec, "joint_entry", None):
            groups[plan.group_id].append(spec)
    return groups.values()


def validate_joint_groups(editions):
    for members in _joint_groups(editions):
        sites = {s.site_id for s in members}
        if len(members) < 2 or None in sites or len(sites) != len(members):
            raise ValueError("JOINT_ENTRY_DISTINCT_SITES")
        if len({_timing(s) for s in members}) != 1:
            raise ValueError("JOINT_ENTRY_SHARED_TIMING")


def joint_menus(active, position):
    menus = {}
    for spec, window in active:
        plan = getattr(spec, "joint_entry", None)
        if plan is not None and position >= (spec.dates()["main_close"].ordinal, spec.decision_slots_per_week):
            menus[spec.edition_id] = (plan.group_id, window)
    return menus


def _protected(frozen, menus):
    """Keep immutable choices and do not force a late withdrawal of a retained Main entry."""
    sealed = {o.edition_id for o in frozen.openings if o.field_frozen}
    protected = defaultdict(set)
    for app in frozen.applications:
        if app.edition_id not in menus or app.status == "withdrawn":
            continue
        group, window = menus[app.edition_id]
        locked = app.locked_through is not None and app.locked_through >= frozen.position
        retained = window == "qualification" and app.origin == "main"
        if locked or retained or app.status == "confirmed" or app.edition_id in sealed:
            protected[app.player_id, group].add(app.edition_id)
    return protected


def _preferred(rows, samples):
    # Reuse the player's already drawn interest sample only on equal scores.
    # An exact double tie remains visible to the normal commitment checks.
    viable = [r for r in rows if r.interested]
    if len(viable) < 2:
        return {r.edition_id for r in viable}, "single" if viable else "none"
    best = max(r.score for r in viable)
    finalists = [r for r in viable if r.score == best]
    if len(finalists) == 1:
        return {finalists[0].edition_id}, "score"
    lowest = min(samples[r.key] for r in finalists)
    keep = {r.edition_id for r in finalists if samples[r.key] == lowest}
    return keep, "sample" if len(keep) == 1 else "unresolved"


def _reviewed_choices(key, position, rows, keep, samples):
    evidence = sorted((r.edition_id, r.evidence, r.interested, r.score, samples[r.key]) for r in rows)
    proof = canonical_hash(["synthetic_joint_entry.v1", key, position, sorted(keep), evidence])
    return {
        row.key: row.model_copy(update={
            "interested": row.interested and row.edition_id in keep,
            "evidence": canonical_hash([row.evidence, proof]),
        })
        for row in rows
    }


def _choices_by_player_and_group(choices, menus):
    by_player = defaultdict(list)
    for row in choices:
        if row.edition_id in menus:
            by_player[row.player_id, menus[row.edition_id][0]].append(row)
    return by_player


def choose_joint_entries(frozen, menus, choices, samples):
    if not menus:
        return choices, {}
    by_player = _choices_by_player_and_group(choices, menus)
    protected = _protected(frozen, menus)
    edits = {}
    counts = defaultdict(Counter)
    for key, rows in by_player.items():
        keep, reason = (protected[key], "protected") if key in protected else _preferred(rows, samples)
        counts[key[1]][reason] += 1
        edits.update(_reviewed_choices(key, frozen.position, rows, keep, samples))
    summary = {group: dict(sorted(values.items())) for group, values in sorted(counts.items())}
    return tuple(edits.get(row.key, row) for row in choices), summary
