"""Use original, authenticated Saved Draw plans at the L5 migration boundary."""

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.canonical_knockout_feeders import (
    CanonicalKnockoutFeederPlan,
    freeze_knockout_feeder_plan,
)
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

KEY = "saved_draw_plans"


def capture_migration_plans(source, events):
    """Derive plans from the L2 Saved bytes already authenticated at import."""
    payload = {
        **source.payload,
        "content": {
            **source.payload["content"],
            "calendar_player_sporting_checkpoint": {
                "fingerprint": source.cp_fp,
                "state": source.cp.model_dump(mode="json"),
            },
        },
    }
    content_hash = source.compat_content_hash()
    plans = {}
    for season, event_id in events:
        if event_id in plans:
            raise ValueError("Duplicate Saved Draw migration event")
        draw = read_saved_fax_draw(
            payload, run_id=source.run_id, branch_id=source.branch_id,
            season=season, event_id=event_id,
        )
        plan = freeze_knockout_feeder_plan(
            source=draw, source_saved_revision_id=source.head_id,
            source_saved_content_hash=content_hash, calendar=source.clock,
        )
        plans[event_id] = plan.model_dump(mode="json")
    return plans


class SavedDrawService(CalendarTourService):
    """Reuse the production adoption reducer with a verified, frozen source."""

    def __init__(self, runtime, command):
        super().__init__(None)
        facts = runtime.summary["facts"]
        origin = facts["migrated_from"]["revision_id"]
        raw = facts[KEY].get(command.data.get("event_id"))
        if raw is None or runtime.head_id != origin:
            raise ValueError("This Saved Draw requires its exact imported source revision")
        plan = CanonicalKnockoutFeederPlan.model_validate_json(u_text(raw))
        if plan.source_saved_revision_id != origin:
            raise G2IntegrityError("Migrated Saved Draw plan names a foreign revision")
        life, prospect = runtime._native_inputs()
        self.inputs = (life, prospect, plan)

    def _apply(self, _session, ctx, state, authority, command, **kwargs):
        return super()._apply(
            None, ctx, state, authority, command, _native_inputs=self.inputs, **kwargs
        )
