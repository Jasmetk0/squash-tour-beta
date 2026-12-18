"""Non-disciplinary warnings over signed Main cuts and exact package schedules."""

from itertools import combinations

from pydantic import Field, StrictInt, model_validator

from beta_engine.domain.rankings.official import FrozenInput


class ReviewedTransfer(FrozenInput):
    """Signed, operator-supplied feasibility for a conservative whole-Edition gap.

    No country, distance or travel-load model is inferred here. A certificate
    concerns one ordered pair and cannot clear an overlapping/unknown schedule.
    """

    from_edition_id: str = Field(min_length=1, max_length=80)
    from_site_id: str = Field(min_length=1, max_length=120)
    to_site_id: str = Field(min_length=1, max_length=120)
    after_position: tuple[StrictInt, StrictInt]
    by_position: tuple[StrictInt, StrictInt]

    @model_validator(mode="after")
    def exact_direction(self):
        if (self.from_site_id == self.to_site_id or self.after_position >= self.by_position
                or min(self.after_position[0], self.by_position[0]) < 0
                or min(self.after_position[1], self.by_position[1]) < 1):
            raise ValueError("Reviewed transfer needs an exact directional window between different venues")
        return self


def reviewed_transfer(source, target, schedule_positions):
    source_positions = schedule_positions(source.schedule(), source.week.ordinal)
    target_positions = schedule_positions(target.schedule(), target.week.ordinal)
    return next((move for move in target.reviewed_transfers
                 if move.from_edition_id == source.edition_id
                 and move.from_site_id == source.site_id and move.to_site_id == target.site_id
                 and move.after_position == max(source_positions)
                 and move.by_position == min(target_positions)), None)


def review_cutoffs(specs, applications, main_cuts, final_fields, closing_now, committing_now, *, schedule_positions):
    active = {app.key: app for app in applications if app.status != "withdrawn"}
    notices = []
    for a, b in combinations(sorted(specs, key=lambda spec: spec.edition_id), 2):
        pair = (a.edition_id, b.edition_id)
        if not (set(pair) <= main_cuts.keys() and set(pair) & (closing_now | committing_now)):
            continue
        a_slots = schedule_positions(a.schedule(), a.week.ordinal)
        b_slots = schedule_positions(b.schedule(), b.week.ordinal)
        if not ({week for week, _ in a_slots} & {week for week, _ in b_slots}):
            continue
        if a_slots & b_slots:
            reason = "potential_schedule_overlap"
        elif not a.site_id or a.site_id != b.site_id:
            if reviewed_transfer(a, b, schedule_positions) or reviewed_transfer(b, a, schedule_positions):
                continue
            reason = "travel_unresolved"
        else:
            continue
        if set(pair) & closing_now:
            players = set(main_cuts[pair[0]]["selected_main"]) & set(main_cuts[pair[1]]["selected_main"])
            for player_id in sorted(players):
                if all((player_id, eid) in active for eid in pair):
                    notices.append({"player_id": player_id, "editions": list(pair), "reason": reason, "timing": "main_close"})
        if set(pair) & committing_now and set(pair) <= final_fields.keys():
            first, second = (final_fields[eid] for eid in pair)
            players = {*first["selected_main"], *first["selected_qualification"]} & {
                *second["selected_main"], *second["selected_qualification"]}
            for player_id in sorted(players):
                if all((app := active.get((player_id, eid))) is not None and app.status == "confirmed" for eid in pair):
                    notices.append({"player_id": player_id, "editions": list(pair), "reason": reason, "timing": "final_commitment"})
    return notices
