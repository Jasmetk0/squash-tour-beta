"""Reviewed native creation options for the local managed Admin pilot.

Only code-owned input profiles are supported. Selecting one does not authorize
a third-party package, a path supplied by a caller or an external release.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.l5store import (
    EMPTY_CREATION,
    EMPTY_SCHEMA,
    FORMAT_L5,
    HEADER_L5,
    NATIVE_CREATION,
    NATIVE_SCHEMA,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.native_creation import create
from beta_engine.experiment_gen2.native_empty import create_empty

MANUAL = "manual-v1"
TOUR = "synthetic-w52-w4-v1"
EDITION = "synthetic-neutral-w52"
CLOCK = RunCalendar(52, 1, 2030, 2)
GENERATION = RunCalendarInitialPoolPreviewRequest(
    world_package_id="official_fax_world", seed=802, target_pool_size=16,
)
PROFILES = (
    {"id": MANUAL, "kind": "manual", "label": "Empty career"},
    {"id": TOUR, "kind": "tour", "label": "Synthetic W52 qualification + main draw",
     "edition_id": EDITION, "entry_count": 10, "adoption_schema": "native_qmain_adoption.v2"},
)


def package():
    kind = "native_qmain_edition.v2"
    scope = "native_qmain_edition"
    calendar = CLOCK.to_metadata()
    return CanonicalPackageDocument.model_validate({
        "schema_version": 1, "package_type": "Category",
        "package_id": f"generated-{EDITION}", "source_version": 1,
        "provenance": {"purpose": "Authored local composition fixtures; no historical source data"},
        "explicit_scope": [scope],
        "entities": [{
            "source_entity_id": EDITION, "entity_kind": kind,
            "entity_schema_version": 2, "scope": scope,
            "payload": {
                "schema_version": kind, "edition_id": EDITION, "name": f"Generated {EDITION}",
                "week": {"calendar": calendar, "season_index": 0, "week": 4},
                "announcement_week": {"calendar": calendar, "season_index": 0, "week": 3},
                "seed": 891, "qualification_slots": [1], "main_slots": [2, 3, 4],
                "geometry": {"main_entrants": 8, "qualification_entrants": 4, "qualifier_spots": 2},
                "point_table": {"champion": 100, "finalist": 60, "semifinal": 30, "quarterfinal": 15,
                                "qualification_winner": 7, "qualification_final": 2},
            },
        }],
    })


def opening(destination, name, key, *, confirmation=None):
    if key is None:
        return create_empty(destination, name=name, confirmation=confirmation)
    if key != TOUR:
        raise ValueError("This configured native profile is unavailable")
    return create(destination, name=name, clock=CLOCK, generation=GENERATION,
                  edition_package=package(), confirmation=confirmation)


def inspect_identity(path: Path, name: str, key: str | None):
    """Check the exact native root origin without writing to the candidate.

    This binds catalogue ownership, not authority to execute/show sporting
    data. Each child then opens its authenticated L5 runtime in the usual way.
    """
    from beta_engine.experiment_gen2.managed_registry import ManagedIdentity

    schema, kind, field = (
        (EMPTY_SCHEMA, EMPTY_CREATION, "native_manual_origin") if key is None
        else (NATIVE_SCHEMA, NATIVE_CREATION, "native_creation")
    )
    if key not in (None, TOUR):
        raise ValueError("Unrecognized managed profile")
    try:
        # Creation publishes a completely closed/checkpointed staging file.
        # Opening that verified private staging name normally would create WAL
        # sidecars and prevent sterile publication; live careers read WAL.
        staging = path.name == "opening.sqlite" and path.parent.name.startswith(".creating-")
        uri = path.as_uri() + "?mode=ro" + ("&immutable=1" if staging else "")
        with closing(sqlite3.connect(uri, uri=True)) as db:
            meta = dict(db.execute("SELECT key,value FROM l5_meta"))
            roots = db.execute("SELECT revision_id,branch_id,root,header FROM l5_revisions WHERE sequence=1").fetchall()
            choices = []
            for revision_id, branch_id, root, raw in roots:
                text = raw.decode() if isinstance(raw, bytes) else raw
                header = json.loads(text)
                if header.get("kind") != kind or header.get("parent_revision_id") is not None:
                    continue
                choices.append((revision_id, branch_id, root, text, header))
            if meta.get("format") != FORMAT_L5 or len(choices) != 1:
                raise ValueError("Not a single managed native opening")
            revision_id, branch_id, root, text, header = choices[0]
            run_id = meta["run_id"]
            origin = header["change_summary"][field]
            if (
                header.get("payload_schema_version") != schema
                or header.get("format") != HEADER_L5
                or digest_text(text) != root or u_text(header) != text
                or (header["run_id"], header["branch_id"], header["revision_id"]) != (run_id, branch_id, revision_id)
                or (origin["run_id"], origin["branch_id"], origin["revision_id"]) != (run_id, branch_id, revision_id)
                or origin["display_name"] != name
            ):
                raise ValueError("Catalogue does not match the native opening")
            if key is not None:
                source = origin["edition_package"]
                expected_package = package()
                if (source["edition_id"], source["package_id"], source["source_fingerprint"]) != (
                    EDITION, expected_package.package_id, expected_package.source_fingerprint,
                ):
                    raise ValueError("Catalogue does not match the reviewed synthetic package")
                if origin["calendar"] != CLOCK.to_metadata():
                    raise ValueError("Catalogue has a foreign synthetic calendar")
            if not db.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (branch_id,)).fetchone():
                raise ValueError("Opening branch is unavailable")
    except (sqlite3.DatabaseError, KeyError, TypeError) as exc:
        raise ValueError("Unverified managed native opening") from exc
    return ManagedIdentity(run_id, branch_id, digest_text(u_text(origin)))
