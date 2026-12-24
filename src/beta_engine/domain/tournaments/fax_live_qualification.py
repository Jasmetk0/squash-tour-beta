"""Receipt binding for the reviewed FAX editions with in-Run Main closure.

No dates are inferred at adoption. A trusted L5 projection reconstructs all
source authorities from the original weeks before issuing this binding.
"""

from typing import Literal

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


class LiveFaxQualification(FrozenInput):
    schema_version: Literal["fax_qualified_field.v1"] = "fax_qualified_field.v1"
    announcement: PrestartWeek | RunWeekPosition
    opening: PrestartWeek | RunWeekPosition
    closing: RunWeekPosition
    qualification: RunWeekPosition
    draw: RunWeekPosition
    play: RunWeekPosition
    notice_fingerprint: Digest
    qualification_receipt: Digest
    field_fingerprint: Digest
    authority_fingerprint: Digest
    official_fingerprint: Digest
    event_fingerprint: Digest
    package_fingerprint: Digest

    def verify(self, source):
        event, inputs = source.source_event, source.draw_input
        if (
            canonical_hash(event.model_dump(mode="json")) != self.event_fingerprint
            or source.run_package_state_fingerprint != self.package_fingerprint
            or inputs.event_id != event.event_id
            or self.field_fingerprint != inputs.entry_field_fingerprint
            or self.authority_fingerprint != inputs.tournament_ranking_authority_fingerprint
            or self.official_fingerprint != inputs.ranking_snapshot_fingerprint
        ):
            raise ValueError("The live FAX Draw lost its exact Edition, field or ranking")
        positions = (self.announcement, self.opening, self.closing, self.qualification, self.draw)
        if (
            self.play.season_index != 0 or self.play.week != event.start_season_week
            or any(t.calendar != self.play.calendar for t in positions)
            or tuple(self.play.ordinal - t.ordinal for t in positions) != (8, 7, 6, 5, 1)
        ):
            raise ValueError("Inconsistent clocks in live FAX Entry evidence")
        return self.announcement
