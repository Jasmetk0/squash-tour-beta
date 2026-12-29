"""Synthetic two-season capacity test. Only aggregate load is comparable to the source review.

Every date, policy, fixture name, choice and result is test-only. No ATP or
Grand Slam source is read, and nothing becomes an Admin creation recipe.
"""
from collections import Counter

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.native_joint_entry import JointEntryChoice
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_bound_main_seeds import _four_dates, _request_with_tiers
from tests.api.test_gen2_concurrent_template_seats import SHORT, _pair
from tests.api.test_gen2_ordinary_template_concurrent_opening import SHAPE
from tests.api.test_gen2_ordinary_template_finals import MIXED
from tests.api.test_gen2_ordinary_template_full_fields import FULL128
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_package import (
    PADDED, SMALL, _selection, _source, award_template, format_template,
)
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline
from tests.api.test_gen2_ordinary_template_two_seasons import HORIZON
from tests.api.test_gen2_rolling_w52_publications import BRIDGE
from tests.support.atp_template_seasons import _finals, rebind_prestart
from tests.support.dense_w52 import MAJORS, MASTER, MASTERS
from tests.support.ordinary_template_season_runner import _planned_slot_counts

EIGHT = (8, 6, 0, 2, 4, 2, 4, 8, 4)
TWO_WEEKS = ((11, 17, 27, 37), (11, 27))
PARALLEL = tuple(
    w for w in range(9, 50)
    if w not in MAJORS and w - 1 not in MAJORS and w not in MASTERS and w - 1 not in TWO_WEEKS[0] and w != 22
)
PAIRS = (0, 4, 8, 12, 16)


def _event(season, week, name):
    return f"synthetic-wave-{season+1}-{week:02d}-{name}"


def _group(season, week):
    return JointEntryChoice(schema_version="synthetic_joint_entry.v1", group_id=f"sites-{season+1}-{week}")


def _fixture(season, week, tier, shape, sample, *, group=None, one_week=False):
    key = _event(season, week, tier)
    source = _source(HORIZON, shape, season=season, week=week, event=key)
    if one_week:
        schedule = source.schedule
        rounds = len(schedule.qualification)
        start = schedule.qualification[0].week
        same_week = type(schedule).on_one_week(
            week=start, qualification=tuple(range(1, rounds + 1)),
            main=tuple(range(rounds + 1, rounds + 1 + len(schedule.main))),
        )
        source = source.model_copy(update={"schedule": same_week})
    if shape == FULL128:
        fmt = sample.components.format_template
    else:
        changes = {} if shape == PADDED else {"qualification_seed_policy": "template-count.v2"}
        fmt = format_template(shape, template_id=f"synthetic:dense-{tier}", **changes)
    award = award_template(shape).model_copy(update={"template_id": "synthetic:dense-points-" + tier})
    item = _selection(source, shape, format_template=fmt, award_template=award,
                      timing_template=sample.components.timing_template)
    profile = item.profile.model_copy(update={"name": key, "site_id": key, "joint_entry": group})
    policy = sample.phase_policy
    if shape != FULL128:
        # A v2 review requires an actual nominated place, absent at joint sites.
        policy = policy.model_copy(update={"schema_version": "phase_rankings.v1", "revision": 3})
    return item.model_copy(update={
        "profile": profile, "phase_policy": policy,
        "nominations": sample.nominations if shape == FULL128 else None,
    })


def _late(season, reduced, regular):
    for index, week in enumerate(MAJORS):
        sample = regular if season and index >= 2 else reduced
        yield _fixture(season, week, "large", FULL128, sample)
    for week in MASTERS:
        yield _fixture(season, week, "middle", MASTER, regular, one_week=week not in TWO_WEEKS[season])
    for i, week in enumerate(PARALLEL):
        options = [("small", SMALL), ("padded", PADDED)]
        if i not in PAIRS:
            options.append(("short", SHORT) if i % 2 else ("eight", EIGHT))
        for tier, shape in options:
            yield _fixture(season, week, tier, shape, regular, group=_group(season, week), one_week=True)


def campaign():
    early, players = _pair(SHORT, 8)
    opening = tuple(rebind_prestart(event, shape) for event, shape in zip(early.editions, (SHORT, SHAPE), strict=True))
    bridge = _selection(_source(HORIZON, SHAPE, event=BRIDGE, week=6), SHAPE,
                        format_template=opening[1].components.format_template)
    reduced, = _four_dates(_request_with_tiers(FULL128, 16, revision=2), FULL128).editions
    regular, = _four_dates(_request_with_tiers(FULL128, 32, explicit=False, revision=3), FULL128).editions
    # S2 W1 uses two live Draws in S1 W52. A third event tests the expiry of S1 W2.
    items = [*opening, _with_notice(bridge),
             _fixture(1, 1, "short", SHORT, regular, group=_group(1, 1)),
             _fixture(1, 1, "full", SHAPE, regular, group=_group(1, 1)),
             _fixture(1, 6, "full", SHAPE, regular)]
    finals = []
    for season in range(2):
        fields = list(_late(season, reduced, regular))
        items.extend(fields)
        cutoff = entry_position(HORIZON, 52 * season + 50)
        spec = _finals(fields[0], season, 15 if not season else 12)
        finals.append(spec.model_copy(update={"week": cutoff, "cutoff_week": cutoff}))
    prior = timeline(period(HORIZON, -4, -1, PROPOSAL), period(HORIZON, 0, 104, LIVE))
    request = early.model_copy(update={
        "package_id": "synthetic-dense-two", "schema_version": MIXED, "calendar": HORIZON,
        "editions": tuple(sorted(items, key=lambda item: item.source.edition_id)),
        "entry_ranking": prior, "finals": tuple(finals),
    })
    return early.model_copy(update={"calendar": HORIZON, "editions": opening}), request, players


def preflight(request):
    document = compile_native_template_package(request)
    pilot = _read_edition_document(document.entities, HORIZON, document.explicit_scope)
    assert pilot.chronological_closure and len(pilot.editions) == 136 and len(pilot.all_finals) == 2
    assert len({s.edition_id for s in pilot.schedule_sources()}) == 138
    totals = _planned_slot_counts(pilot.editions, pilot.all_finals)
    for season, finals in enumerate(pilot.all_finals):
        rows = [e for e in pilot.editions if e.week.season_index == season]
        eligible = {r.edition_id for r in eligible_sources(pilot, spec=finals)}
        assert len(rows) == 68 and eligible == {r.edition_id for r in rows}
        assert finals.direct_entry_event_ids == (_event(season, MAJORS[0], "large"),)
        major = [r for r in rows if r.shape.main_entrants == 128]
        assert [r.source_event().seeds_count for r in major] == ([16] * 4 if not season else [16, 16, 32, 32])
        assert all(r.wild_card_slots == 8 and r.shape.qualification_entrants == 128 for r in major)
        weeks = Counter()
        for row in rows:
            plan = row.schedule()
            weeks.update({x.week.ordinal + 1 for x in (*plan.qualification, *plan.main)})
        weeks[finals.week.ordinal + 1] += 1
        assert len(weeks) == (45 if not season else 43)
        assert sum(count > 1 for count in weeks.values()) == 21 and max(weeks.values()) == 3
        assert {week for week in totals if (week - 1)//52 == season} == set(weeks)
        assert sum(n for w in weeks for _, n in totals[w]) == 15 + sum(row.shape.population - 1 for row in rows)
    return document.source_fingerprint, {w: sum(n for _, n in slots) for w, slots in totals.items()}
