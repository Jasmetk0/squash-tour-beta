"""One reviewed, immutable future birthday catalog for native sport-rng.v3."""

from dataclasses import asdict

from beta_engine.application.native_calendar_cohort_service import build_native_calendar_cohort
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.domain.saved_run_prospect_source import (
    RUN_PROSPECT_SOURCE_COMPONENT_KEY,
    RUN_PROSPECT_SOURCE_SCHEMA,
    RunProspectSourceSnapshot,
    _fingerprint,
    _snapshot_component,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _row(record):
    row = asdict(record)
    del row["run_id"]  # owner is authenticated once by the enclosing source
    for name in ("profile", "development", "potential", "trait"):
        row["traits" if name == "trait" else name] = row.pop(name + "_json")
    return row


def generate(world, packages, clock, target):
    stream = world_stream(world)
    if stream is None:
        raise ValueError("Native opening cohorts require sport-rng.v3")
    projection = WorldPackageRunAdapter.project_countries(packages, package_id=world.world_package_id)
    rows = []
    for season in range(clock.season_count):
        cohort = build_native_calendar_cohort(
            clock=clock, run_id=world.run_id, world_id=world.world_package_id,
            season_index=season, countries=list(projection.countries),
            base_annual_intake_target=target, country_content_fingerprint=projection.content_fingerprint,
            sport_rng=stream,
        )
        # The opening population already owns W1. No backfill or rescheduling.
        rows.extend(_row(r) for r in cohort.records if season or r.season_week > 1)
    records = tuple(sorted(rows, key=lambda row: row["prospect_id"]))
    ids = {row["prospect_id"] for row in records}
    if len(ids) != len(records) or ids.intersection(p.player_id for p in world.players):
        raise ValueError("Native future cohort identity collision")
    return RunProspectSourceSnapshot(
        RUN_PROSPECT_SOURCE_SCHEMA, world.run_id, records, _fingerprint(run_id=world.run_id, records=records),
    )


def install(opening, packages, origin, target):
    source = generate(opening.world, packages, opening.clock, target)
    opening.payload["content"][RUN_PROSPECT_SOURCE_COMPONENT_KEY] = _snapshot_component(source)
    origin["future_cohort"] = proof(source)
    return source


def proof(source):
    return {"fingerprint": source.fingerprint, "birthdays": len(source.records)}


def verify(rt, packages, origin, target):
    if target is None:
        if rt.source is not None or "future_cohort" in origin:
            raise G2IntegrityError("Unreviewed native cohort source")
        return
    if rt.source is None or origin.get("future_cohort") != proof(rt.source):
        raise G2IntegrityError("Native cohort differs from its reviewed source")
    if rt.head_id == origin["revision_id"]:
        expected = generate(rt.world, packages, rt.clock, target)
        if expected != rt.source:
            raise G2IntegrityError("Native cohort cannot be regenerated from the frozen World")
