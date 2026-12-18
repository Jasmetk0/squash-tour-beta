"""Explicit, exact-head read-only inspection of the unstarted native FAX W1 frame."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthState,
)
from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.experiment_gen2.fax_neutral_setup import (
    _require_pinned_head,
    audit_setup,
)
from beta_engine.experiment_gen2.fax_setup_opening_frame import PHASE
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_OPENING_FRAME,
    FAX_SETUP_SCHEMA,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import (
    G2ConflictError,
    G2IntegrityError,
)


@dataclass(frozen=True, slots=True)
class FaxOpeningInspection:
    """Detached scalar evidence, not a mutable runtime or sporting authority."""

    run_id: str
    branch_id: str
    revision_id: str
    root: str
    source_health_revision_id: str
    season_index: int
    week: int
    calendar_year: int
    year_week: int
    reviewed_draw_edition_ids: tuple[str, ...]
    population_size: int
    fresh_health_profiles: int
    ranked_players: int
    slot_cursor: int
    game_count: int
    checkpoint_fingerprint: str
    tour_fingerprint: str


@contextmanager
def _read_snapshot(reader, run_id, branch_id, expected_head):
    reader.assert_same_file()
    reader.db.execute("BEGIN")
    try:
        if reader.branch_head(run_id, branch_id) != expected_head:
            raise G2ConflictError("Saved FAX opening HEAD changed")
        if reader.db.execute(
            "SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (branch_id,)
        ).fetchone():
            raise G2IntegrityError(
                "Native FAX opening inspection refuses a Working Draft"
            )
        yield
    finally:
        reader.db.execute("ROLLBACK")
        reader.assert_same_file()


def _inspected_frame(reader, run_id, branch_id, expected_head):
    header = reader.read_header(run_id, *expected_head)
    if (
        header.get("payload_schema_version") != FAX_SETUP_SCHEMA
        or header["kind"] != FAX_SETUP_OPENING_FRAME
        or header["sequence"] != 9
    ):
        from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

        raise G2Unsupported(
            "Inspection requires the exact reviewed FAX W1 opening frame"
        )
    verified = audit_setup(reader, run_id, branch_id, expected_head=expected_head)
    if (verified["head"], verified["root"], verified["phase"], verified["steps"]) != (
        *expected_head,
        PHASE,
        8,
    ):
        raise G2IntegrityError(
            "Native FAX opening frame audit did not verify this HEAD"
        )

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime(reader, run_id, branch_id)) as runtime:
        runtime._native_writer = None
        runtime._decode(
            *expected_head,
            header,
            expected_head=expected_head,
            fax_frame_inspection=True,
        )
        checkpoint, tour = runtime.cp, runtime.state
        source = checkpoint.competition_root
        if (
            not isinstance(source, FaxSportingRoot)
            or source.source_saved_head != header["parent_revision_id"]
            or tour.competition_root_saved_head != expected_head[0]
            or checkpoint.week != tour.week
            or tour.week.ordinal != 0
            or tour.slot_cursor
            or checkpoint.events
            or tour.editions
            or tour.receipts
            or tour.transitions
            or runtime.mirror is not None
            or runtime.world is None
            or not isinstance(runtime.health, CalendarInitialHealthState)
            or len(tour.rankings) != 1
        ):
            raise G2IntegrityError(
                "Decoded FAX W1 is not an unstarted owned opening frame"
            )
        packages = load_saved_run_package_state(
            runtime.payload, run_id=run_id, branch_id=branch_id
        )
        draws = tuple(
            sorted(
                row.payload["event_id"]
                for row in packages.entities
                if row.source_package_id == DRAWS
                and row.entity_kind == "fax_opening_draw.v1"
            )
        )
        week = tour.week
        return FaxOpeningInspection(
            run_id=run_id,
            branch_id=branch_id,
            revision_id=expected_head[0],
            root=expected_head[1],
            source_health_revision_id=source.source_saved_head,
            season_index=week.season_index,
            week=week.week,
            calendar_year=week.calendar_position.calendar_year,
            year_week=week.calendar_position.year_week,
            reviewed_draw_edition_ids=draws,
            population_size=len(runtime.world.players),
            fresh_health_profiles=len(runtime.health.players),
            ranked_players=len(tour.rankings[0].rows),
            slot_cursor=tour.slot_cursor,
            game_count=len(checkpoint.events),
            checkpoint_fingerprint=runtime.cp_fp,
            tour_fingerprint=runtime.tour_fingerprint,
        )


def inspect_reviewed_fax_opening_frame(path, *, run_id, branch_id, expected_head):
    """Cold-open the exact current stage-nine frame without live runtime capabilities."""
    _require_pinned_head(expected_head)
    location = Path(path).resolve(strict=True)
    identity = location.stat()
    with closing(
        L5Store.inspection_reader(
            str(location), run_id, (identity.st_dev, identity.st_ino)
        )
    ) as reader:
        reader.db.execute("PRAGMA query_only=ON")
        with _read_snapshot(reader, run_id, branch_id, expected_head):
            view = _inspected_frame(reader, run_id, branch_id, expected_head)
        # Recheck current reality outside the long audit snapshot. Drafts created
        # while it ran do not silently turn into acceptable cold-open state.
        with _read_snapshot(reader, run_id, branch_id, expected_head):
            pass
        return view
