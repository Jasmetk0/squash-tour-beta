"""Private synthetic W52 stress fixture. Never register this as a managed or historical package."""
from collections import Counter

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_joint_entry import JointEntryChoice
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_concurrent_template_seats import PADDED, SHORT, _pair
from tests.api.test_gen2_ordinary_template_concurrent_opening import SHAPE
from tests.api.test_gen2_ordinary_template_full_fields import FULL128
from tests.api.test_gen2_ordinary_template_large_campaign import _large
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, _selection, _source, award_template, format_template,
)
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline
from tests.api.test_gen2_phase_publications import phase_request
from tests.api.test_gen2_rolling_w52_publications import BRIDGE
from tests.support.ordinary_template_season_runner import _planned_slot_counts

# Q starts. Invented dates and points. Each tier owns a distinct versioned pair
# of geometry and award components even where two physical brackets coincide.
MAJORS = (13, 25, 35, 47)
MASTERS = (11, 17, 21, 27, 31, 37, 41, 45, 49)
MASTER = (56, 49, 0, 7, 4, 16, 14, 64, 4)
PARALLEL = (("gold", SHAPE), ("open", SHORT), ("classic", PADDED))


def _ordinary(week, tier, shape, sample, group=None, season=0):
    eid = f"synthetic-wave-{season+1}-{week:02d}-{tier}"
    source = _source(CLOCK, shape, event=eid, season=season, week=week)
    fmt = format_template(shape, template_id=f"synthetic:{tier}", qualification_seed_policy="template-count.v2")
    points = award_template(shape).model_copy(update={"template_id": f"synthetic:points-{tier}"})
    item = _selection(source, shape, format_template=fmt, award_template=points,
                      timing_template=sample.components.timing_template)
    policy = sample.phase_policy.model_copy(update={"revision": 3, "lucky_loser_reference": "qualification_entry"})
    profile = item.profile.model_copy(update={
        "site_id": eid, "name": f"Synthetic {tier} W{week}", "joint_entry": group,
    })
    return item.model_copy(update={"profile": profile, "phase_policy": policy})


def _major(week):
    # Reuse the reviewed nomination and reserve orders, rebinding the schedule
    # to this two-year clock before compilation.
    base = _large(0, MAJORS.index(week)+1, week, FULL128)
    source = _source(CLOCK, FULL128, event=f"synthetic-wave-1-{week:02d}-major", week=week)
    item = _selection(source, FULL128, format_template=base.components.format_template,
                      award_template=base.components.award_template)
    profile = item.profile.model_copy(update={"name": f"Synthetic Grand Slam W{week}"})
    return item.model_copy(update={"nominations": base.nominations, "profile": profile})


def _week_fields(week, sample):
    if week in MAJORS:
        return (_major(week),)
    if week in MASTERS:
        return (_ordinary(week, "masters", MASTER, sample),)
    group = JointEntryChoice(schema_version="synthetic_joint_entry.v1", group_id=f"sites-{week}")
    return tuple(_ordinary(week, tier, shape, sample, group) for tier, shape in PARALLEL)


def _waves():
    sample = phase_request().editions[-1]
    for week in range(9, 52, 2):
        yield from _week_fields(week, sample)
    # Main applications already open in S1 W51. S2 W6 checks expiry of W2.
    yield _ordinary(4, "gold", SHAPE, sample, season=1)


def campaign():
    early, players = _pair(SHORT, 8)
    bridge = _selection(_source(CLOCK, SHAPE, event=BRIDGE, week=6), SHAPE,
                        format_template=early.editions[1].components.format_template)
    periods = timeline(period(CLOCK, -4, -1, PROPOSAL), period(CLOCK, 0, 57, LIVE))
    items = (*early.editions, _with_notice(bridge), *_waves())
    ordered = tuple(sorted(items, key=lambda item: item.source.edition_id))
    return early, early.model_copy(update={"editions": ordered, "entry_ranking": periods}), players


def preflight(request, *, expected_source=None):
    document = compile_native_template_package(request)
    if expected_source is not None:
        assert document.source_fingerprint == expected_source
    specs = _read_edition_document(document.entities, request.calendar, document.explicit_scope).editions
    slots = _planned_slot_counts(specs, ())
    fields = Counter(s.shape.main_entrants for s in specs if s.first_play.season_index == 0)
    assert fields == {28: 19, 32: 11, 56: 9, 128: 4}
    totals = {w: sum(n for _, n in entries) for w, entries in slots.items()}
    assert sum(totals.values()) == sum(s.shape.population - 1 for s in specs)
    assert sum(n for w, n in totals.items() if w <= 52) == 98 + 59 + 4*239 + 9*76 + 9*(59+39+55)
    assert totals[56] + totals[57] == 59
    print("Compiled", document.source_fingerprint, "S1 fields", dict(fields),
          "planned matches through S2 W5", sum(totals.values()), flush=True)
    return totals
