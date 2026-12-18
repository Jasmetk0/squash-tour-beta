"""Equivalent projection for the closed, authenticated reviewed W1 command set."""

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.players.saved_player_tour_entry_triggers import (
    PLAYER_TOUR_ENTRY_COMPONENT_KEY as TRIGGERS,
)
from beta_engine.domain.players.saved_player_tour_entry_triggers import (
    load_saved_tour_entry_triggers,
)
from beta_engine.domain.saved_run_prospect_source import (
    RUN_PROSPECT_SOURCE_COMPONENT_KEY,
)
from beta_engine.domain.tournaments.saved_tournament_application_submissions import (
    TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY as SUBMISSIONS,
)
from beta_engine.domain.tournaments.saved_tournament_application_submissions import (
    load_saved_application_submissions,
)
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

ACTIONS = frozenset({"adopt-saved-draw", "next-slot", "confirm-result"})


class ReviewedW1Projection:
    """Keep the original signed Entry and reproduce first-capture empty triggers."""

    def __init__(self, runtime):
        scope = {"run_id": runtime.run_id, "branch_id": runtime.branch_id}
        self.submission_digest = runtime.header["components"].get(SUBMISSIONS)
        self.empty = {"fingerprint": digest_text("[]"), "triggers": []}
        self.empty_text = u_text(self.empty)
        rows = load_saved_application_submissions(runtime.payload, **scope)
        if not rows or any(
            row.event_id not in runtime._fax_draws
            or not isinstance(row.submission_week, PrestartWeek)
            for row in rows
        ):
            raise G2IntegrityError(
                "Experimental W1 requires its original prestart applications"
            )
        if load_saved_tour_entry_triggers(runtime.payload, **scope) is not None:
            raise G2IntegrityError(
                "Experimental opening frame already has Tour entry triggers"
            )
        self.check(runtime)

    def check(self, runtime):
        content = runtime.payload["content"]
        manifests = runtime.header["components"]
        submissions = content.get(SUBMISSIONS)
        if (
            runtime.source is not None
            or RUN_PROSPECT_SOURCE_COMPONENT_KEY in content
            or runtime.state.week.ordinal != 0
            or submissions is None
            or digest_text(u_text(submissions)) != self.submission_digest
            or manifests.get(SUBMISSIONS) != self.submission_digest
        ):
            raise G2IntegrityError(
                "Experimental W1 no longer has its original Entry/source"
            )
        had_capture = runtime.header["sequence"] >= 10
        if had_capture:
            if (
                TRIGGERS not in content
                or u_text(content[TRIGGERS]) != self.empty_text
                or manifests.get(TRIGGERS) != digest_text(self.empty_text)
            ):
                raise G2IntegrityError("Experimental W1 Saved triggers changed")
        elif TRIGGERS in content or TRIGGERS in manifests:
            raise G2IntegrityError(
                "Experimental opening frame must not have a trigger component"
            )

    def capture(self, runtime):
        self.check(runtime)
        # Match the first stock non-slot capture exactly, without creating any
        # first Tour Entry authority or re-encoding untouched submissions.
        return {} if TRIGGERS in runtime.payload["content"] else {TRIGGERS: self.empty}
