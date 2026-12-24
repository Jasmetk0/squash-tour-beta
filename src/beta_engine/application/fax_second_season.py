"""Opt-in FAX 2001/2002 fixture. Materialize only for a fresh, reviewed test setup.

The old Calendar has Edition IDs only. Its mapping to Series lives in S2
provenance, leaving every S1 byte intact. The Setup grants no public knowledge,
Entry, ranking publication or right to resume a late S1 checkpoint.
"""

from dataclasses import dataclass
from typing import Literal

from beta_engine.application.calendar_package_run_adapter import CALENDAR_EVENT_ENTITY_KIND
from beta_engine.application.fax_reference_entry_schedule import (
    FaxEntryDates, ordinary_dates, plan_regular_entries,
)
from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    PRE_ALPHA_FAX_ACCEPTANCE_CALENDAR_SCHEMA, PreAlphaFaxAcceptanceCalendarSource, fax_reference_point_blocker,
)
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY, FaxReferenceFinalsPlan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, PackageEntity, PackageType, SourceReference, canonical_hash,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import build_fax_finals_bracket_topology
from beta_engine.domain.tournaments.models import SeasonCalendar, SeasonCalendarMetadata, TournamentTemplate

# canonical_hash([owner delta in tests/support, original Finals V1]).
# A new review is required for a different calendar or a different Race.
_REVIEW = "54068cf8c482df44d4307dcb62dba2766e265dc61b9acc55a36896bfb99a49a6"
_SERIES = "fax-reference-series-v1"
_KIND = "fax.tournament_series.v1"
_SEASON = "2001/2002"


@dataclass(frozen=True, slots=True)
class SecondSeason:
    setup_json: str
    entries: tuple[FaxEntryDates, ...]
    predecessor_json: str

    @property
    def setup(self):
        return CanonicalPackageDocument.model_validate_json(self.setup_json)


def _series_id(key):
    return f"FAX-SERIES-{key}"


def _edition_id(key):
    return f"FAX-ACCEPT-2001-WT-{key}"


def _series_document(names):
    return CanonicalPackageDocument(
        package_type=PackageType.SERIES, package_id=_SERIES, source_version=1,
        explicit_scope=("series",), provenance={"review": _REVIEW},
        entities=tuple(PackageEntity(
            source_entity_id=_series_id(key), entity_kind=_KIND, scope="series",
            payload={"series_id": _series_id(key), "name": name},
        ) for key, name in sorted(names.items())),
    )


def _link_series(entity):
    if entity.entity_kind != CALENDAR_EVENT_ENTITY_KIND:
        return entity
    key = entity.payload["event_level_overrides"]["series_id"]
    ref = SourceReference(source_package_id=_SERIES, source_entity_id=key, expected_entity_kind=_KIND)
    return entity.model_copy(update={"references": (ref,)})


def _lineup(previous, delta):
    for key, event in previous.items():
        if key not in delta["removed"]:
            yield key, delta["category_changes"].get(key, event.category), delta["moved"].get(key, event.season_week)
    for key, row in delta["new"].items():
        yield key, row["category"], row["week"]


def _event(key, index, week, template, points, prior):
    event = PreAlphaFaxAcceptanceCalendarSource._event(
        season=_SEASON, index=index, template=template, ranking_points_table=points, season_week=week,
    )
    event.event_id = _edition_id(key)
    event.event_level_overrides = {
        "pre_alpha_release_fixture": True, "series_id": _series_id(key),
        "edition_plan_id": f"FAX-PLAN-2001-WT-{key}",
    }
    if prior is not None:
        # The target Category supplies the draw and awards, not the organizer.
        event.host_country, event.host_city, event.region = prior.host_country, prior.host_city, prior.region
        event.travel_group, event.cluster_id = prior.travel_group, prior.cluster_id
        event.prestige = prior.prestige
        event.event_name = prior.event_name
    else:
        event.event_name = f"FAX Test {key}"
    return event


class SecondSeasonFinals(FaxReferenceFinalsPlan):
    """Same V1 sporting format with an independent, strict S2 identity."""

    season: Literal["2001/2002"]
    finals_event_id: Literal["FAX-ACCEPT-2001-WT-FINALS"]

    @staticmethod
    def planned_announcement() -> RunWeekPosition:
        return RunWeekPosition(calendar=RunCalendar.fax_default(), season_index=1, week=60)


def _finals(plan):
    data = plan.model_dump(mode="json")
    data.update(
        season=_SEASON, finals_event_id=_edition_id("FINALS"),
        direct_entry_event_ids=[_edition_id(eid.rsplit("-", 1)[1]) for eid in plan.direct_entry_event_ids],
    )
    return SecondSeasonFinals.model_validate(data)


def _authorities(source, previous, finals):
    templates = tuple(TournamentTemplate.model_validate(previous[key].template_snapshot) for key in ("001", "002"))
    if any(t.duration_in_season_weeks != 1 for t in templates):
        raise ValueError("S2 requires the reviewed single-week templates")
    if [(t.category, t.host_country) for t in templates] != [("GOLD", "ENG"), ("PLATINUM", "QAT")]:
        raise ValueError("Expected the two reviewed FAX World Tour templates")
    registry = source.calendar_validation_service.category_points_service
    points = registry.get(_SEASON) if registry is not None else None
    if not points or not points.initialized:
        raise ValueError("Initialize the S2 Category points explicitly before materialization")
    tables = {row.category: row.ranking_points_table for row in points.categories}
    tables["FINALS"] = finals.ranking_points_table
    return {t.category: (t, tables.get(t.category, {})) for t in (*templates, finals.template())}


def _calendar(source, events, parent):
    events.sort(key=lambda event: event.event_id)
    warnings, errors = source.calendar_validation_service.validate_calendar_events(events)
    if errors:
        raise ValueError(f"S2 Calendar validation failed: {errors}")
    digest = canonical_hash([_REVIEW, parent, [e.model_dump(mode="json") for e in events]])
    for event in events:
        event.calendar_fingerprint = digest
        if event.category == "FINALS":
            build_fax_finals_bracket_topology(event)
        elif fax_reference_point_blocker(event):
            raise ValueError(f"Incomplete S2 point authority for {event.event_id}")
    return SeasonCalendar(
        season=_SEASON, events=events, validation_warnings=warnings,
        metadata=SeasonCalendarMetadata(
            season=_SEASON, season_start_calendar_year=2001, season_start_year_week=37,
            total_season_weeks=61, event_count=len(events), build_fingerprint=digest,
            source_template_count=3, dry_run=True,
        ),
    )


def _checked_base(source, clock, first, finals, delta):
    if canonical_hash([delta, finals.model_dump(mode="json")]) != _REVIEW:
        raise ValueError("Unreviewed FAX S2 delta or Finals inputs")
    if clock != finals.planned_announcement().calendar or clock.season_count < 2:
        raise ValueError("Expected a FAX Run with room for S2")
    baseline = source.build_calendar(finals_plan=finals)
    expected = source._calendar_document(
        baseline, source_version=1, adapter=PRE_ALPHA_FAX_ACCEPTANCE_CALENDAR_SCHEMA,
        evidence={FINALS_KEY: finals.model_dump(mode="json")},
    )
    if first.source_fingerprint != expected.source_fingerprint:
        raise ValueError("S2 requires the original reviewed S1 Calendar with Finals")
    previous = {e.event_id.removeprefix("FAX-ACCEPT-WT-"): e for e in baseline.events}
    if set(previous) != {*(f"{i:03d}" for i in range(1, 80)), "FINALS"}:
        raise ValueError("Incomplete S1 Edition identities")
    return baseline, previous


def _season_events(source, previous, delta, plan):
    authorities = _authorities(source, previous, plan)
    names = {key: event.event_name for key, event in previous.items()}
    events = []
    for index, (key, category, week) in enumerate(_lineup(previous, delta)):
        template, points = authorities[category]
        event = _event(key, index, week, template, points, previous.get(key))
        if key in delta["new"] and event.host_country != delta["new"][key]["host"]:
            raise ValueError("S2 template no longer matches the proposed host")
        names[key] = event.event_name
        if category == "FINALS":
            event.event_level_overrides.update({
                FINALS_KEY: plan.model_dump(mode="json"),
                "native_announcement_week": plan.planned_announcement().model_dump(mode="json"),
            })
        events.append(event)

    plan.validate_calendar(events)
    return names, events


def prepare_second_season(
    source: PreAlphaFaxAcceptanceCalendarSource, *, clock: RunCalendar,
    first: CanonicalPackageDocument, finals: FaxReferenceFinalsPlan, delta: dict,
) -> SecondSeason:
    """Build the additional Series + Calendar Setup, without changing either registry."""
    baseline, previous = _checked_base(source, clock, first, finals, delta)
    plan = _finals(finals)
    names, events = _season_events(source, previous, delta, plan)
    calendar = _calendar(source, events, first.source_fingerprint)
    document = source._calendar_document(
        calendar, source_version=1, adapter=delta["schema_version"],
        evidence={
            "review": _REVIEW, "s1_fingerprint": first.source_fingerprint, FINALS_KEY: plan.model_dump(mode="json"),
            "s1_series": {event.event_id: _series_id(key) for key, event in previous.items()},
        },
    )
    linked = document.model_copy(update={"entities": tuple(map(_link_series, document.entities))})
    setup = CanonicalPackageDocument(
        package_type=PackageType.SETUP, package_id="fax-second-season-v1", source_version=1,
        explicit_scope=(), children=(_series_document(names), linked),
    )
    # 001–004 now occur inside a Run. Their approved YW29–32 notices
    # and YW36/S2 W1/W2 draws map to the same offsets as regular entries.
    dates = tuple(ordinary_dates(e.event_id, RunWeekPosition(
        calendar=clock, season_index=1, week=e.season_week,
    )) for e in events if e.category != "FINALS")
    entries = plan_regular_entries(baseline.events, clock) + dates
    return SecondSeason(setup.model_dump_json(), entries, first.model_dump_json())
