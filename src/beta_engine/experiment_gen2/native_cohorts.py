"""One reviewed, immutable birthday catalog for native sport-rng.v3."""

from contextlib import closing
from copy import deepcopy
from dataclasses import asdict
from functools import partial

from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state

from beta_engine.application.native_calendar_cohort_service import build_native_calendar_cohort
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.domain.saved_run_prospect_source import (
    RUN_PROSPECT_SOURCE_COMPONENT_KEY,
    RUN_PROSPECT_SOURCE_SCHEMA,
    RunProspectSourceSnapshot,
    _epoch_component,
    load_saved_run_prospect_source,
    validate_run_prospect_source_extension,
    _fingerprint,
    _snapshot_component,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def _row(record):
    row = asdict(record)
    del row["run_id"]  # owner is authenticated once by the enclosing source
    for name in ("profile", "development", "potential", "trait"):
        row["traits" if name == "trait" else name] = row.pop(name + "_json")
    return row


def _builder(world, packages, target):
    stream = world_stream(world)
    if stream is None:
        raise ValueError("Native opening cohorts require sport-rng.v3")
    projection = WorldPackageRunAdapter.project_countries(packages, package_id=world.world_package_id)
    return partial(
        build_native_calendar_cohort, run_id=world.run_id, world_id=world.world_package_id,
        countries=list(projection.countries), base_annual_intake_target=target,
        country_content_fingerprint=projection.content_fingerprint, sport_rng=stream,
    )


def _generate_rows(build, clock, *, first=0, include_opening=True):
    for season in range(first, clock.season_count):
        cohort = build(clock=clock, season_index=season)
        # Historical commands omitted S0 W1. Preserve their signed prefix verbatim.
        yield from (_row(r) for r in cohort.records if include_opening or season or r.season_week > 1)


def generate(world, packages, clock, target, *, include_opening=True):
    rows = _generate_rows(_builder(world, packages, target), clock, include_opening=include_opening)
    return _catalog(world, rows)


def _catalog(world, rows):
    records = tuple(sorted(rows, key=lambda row: row["prospect_id"]))
    ids = {row["prospect_id"] for row in records}
    if len(ids) != len(records) or ids.intersection(p.player_id for p in world.players):
        raise ValueError("Native future cohort identity collision")
    return RunProspectSourceSnapshot(
        RUN_PROSPECT_SOURCE_SCHEMA, world.run_id, records, _fingerprint(run_id=world.run_id, records=records),
    )


def install(payload, origin, source):
    payload["content"][RUN_PROSPECT_SOURCE_COMPONENT_KEY] = _snapshot_component(source)
    origin["future_cohort"] = proof(source)


def proof(source):
    return {"fingerprint": source.fingerprint, "birthdays": len(source.records)}


def _require_absent(source, origin):
    if source is not None or "future_cohort" in origin:
        raise G2IntegrityError("Unreviewed native cohort source")


def _check_review(source, origin, target):
    if target is None:
        _require_absent(source, origin)
        return
    if source is None or origin.get("future_cohort") != proof(source):
        raise G2IntegrityError("Native cohort differs from its reviewed source")


def verify(rt, packages, origin, target):
    _check_review(rt.source, origin, target)
    if target is None or rt.head_id != origin["revision_id"]:
        return
    include = origin["command"].get("opening_intake") is not None
    if generate(rt.world, packages, rt.clock, target, include_opening=include) != rt.source:
        raise G2IntegrityError("Native cohort cannot be regenerated from the frozen World")


def review_extension(rt, season_count):
    """Prepare a strictly append-only epoch for a future Run-wide extension.

    A single Branch may inspect this proposal. Only the Run-wide calendar
    transaction may publish it, together with all affected Saved heads.
    """
    clock = rt.clock.extend_to(season_count)
    origin = rt.summary["facts"]["native_creation"]
    target = origin["command"].get("cohort_target")
    _check_review(rt.source, origin, target)
    if target is None or rt.pending:
        raise ValueError("A clean Saved career with an explicit future cohort is required")
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    with selected(world_stream(rt.world)):
        build = _builder(rt.world, packages, target)
        include = origin["command"].get("opening_intake") is not None
        if _catalog(rt.world, _generate_rows(build, rt.clock, include_opening=include)) != rt.source:
            raise G2IntegrityError("Invalid cohort prefix")
        additional = _generate_rows(build, clock, first=rt.clock.season_count)
        combined = _catalog(rt.world, (*deepcopy(rt.source.records), *additional))
    start = rt.clock.season_count * rt.clock.weeks_per_year
    component = _epoch_component(((0, deepcopy(rt.source)), (start, combined)), rt.run_id)
    payload = {"run": {"run_calendar": clock.to_metadata()},
               "content": {RUN_PROSPECT_SOURCE_COMPONENT_KEY: component}}
    parsed = load_saved_run_prospect_source(payload, run_id=rt.run_id)
    validate_run_prospect_source_extension(rt.source, parsed)
    return payload


def _inventory(reader):
    if reader.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
        raise G2ConflictError("Review requires clean Saved heads on every Branch")
    heads = reader.db.execute(
        "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
    ).fetchall()
    missing = reader.db.execute(
        "SELECT branch_id FROM l5_revisions EXCEPT SELECT branch_id FROM l5_branches LIMIT 1"
    ).fetchone()
    if not heads or missing:
        raise G2IntegrityError("Missing Branch inventory")
    return heads


def _review_heads(reader, heads, season_count):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    proposal = None
    for pointer, rid, root in heads:
        header = reader.read_header(reader.run_id, rid, root)
        owner = header.get("sporting_branch_id", pointer)
        with closing(L5Runtime.open(reader, reader.run_id, owner, pointer=pointer, recover=False)) as rt:
            if (rt.head_id, rt.head_root) != (rid, root):
                raise G2ConflictError("Branch moved during cohort review")
            if proposal is None:
                proposal = review_extension(rt, season_count)
                opening = rt.summary["facts"]["native_creation"]
                original = rt.source
            elif rt.summary["facts"]["native_creation"] != opening or rt.source != original:
                raise G2IntegrityError("Branches differ in native cohort origin or source")
        del rt
    return proposal


def review_run_extension(store, season_count):
    """Read one consistent Run snapshot. No calendar or sporting writes.

    A future publication must recheck the complete inventory and drafts under
    its own writer transaction. The review fingerprint is not write authority.
    """
    from beta_engine.domain.run_packages import canonical_hash

    with closing(store.fresh_reader()) as reader:
        reader.assert_same_file()
        version = reader.db.execute("PRAGMA data_version").fetchone()
        reader.db.execute("BEGIN")
        heads = _inventory(reader)
        proposal = _review_heads(reader, heads, season_count)
        reader.db.rollback()
        reader.assert_same_file()
        if reader.db.execute("PRAGMA data_version").fetchone() != version:
            raise G2ConflictError("Run changed during cohort review")
    # The strict epoch parser already authenticated every row. Do not
    # serialize both catalogs into another large temporary JSON string.
    component = proposal["content"][RUN_PROSPECT_SOURCE_COMPONENT_KEY]
    fingerprint = canonical_hash([store.run_id, heads, proposal["run"], component["fingerprint"]])
    return {"run_id": store.run_id, "heads": heads, "proposal": proposal, "preview_fingerprint": fingerprint}
