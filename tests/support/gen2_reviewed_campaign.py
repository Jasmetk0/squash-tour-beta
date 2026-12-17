"""Generated W52 source using existing approved Q/Main template windows."""

from dataclasses import dataclass

from tests.api.test_gen2_native_qmain_cross_week import CrossWeekCompositionCase
from tests.support.gen2_native import NativeScenario
from tests.support.gen2_native_qmain import (
    CompositionCase,
    PaddedCompositionCase,
    published_professionals,
)

SCOPE = "native_qmain_reviewed_campaign.v1"
SMALL = {"main": 4, "qualification": 4, "qualifier_spots": 1, "main_seed_count": 1}
LARGE = {"main": 8, "qualification": 4, "qualifier_spots": 2}


@dataclass(frozen=True)
class Window:
    season: int
    week: int
    template: str

    def members(self):
        for suffix in ("a", "b"):
            eid = f"synthetic-reviewed-s{self.season + 1}-w{self.week:02d}-{suffix}"
            if self.template == "same-week-padded.v1":
                case = PaddedCompositionCase(eid)
            elif suffix == "b" and self.template.startswith("shared-qualification"):
                case = CrossWeekCompositionCase(eid, **SMALL)
            else:
                geometry = LARGE if self.template == "shared-qualification-main.v1" else SMALL
                case = CompositionCase(eid, **geometry)
            entity = case.category()["entities"][0]
            entity["scope"] = SCOPE
            raw = entity["payload"]
            cross = "qualification_week" in raw
            raw["week"].update(season_index=self.season, week=self.week + cross)
            raw["announcement_week"].update(season_index=self.season, week=self.week - 1)
            raw["seed"] += self.season * 52 + self.week + (suffix == "b")
            if cross:
                raw["qualification_week"] = {**raw["week"], "week": self.week}
            yield case, entity

    def approve(self, tour, previous=()):
        view = tour.view()
        assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (self.season, self.week - 2)
        eligible = {p["player_id"] for p in view["players"] if p["age"] <= 41}
        players = [pid for pid in published_professionals(view) if pid in eligible]
        # Favor deliberate re-entry of still eligible players at subsequent windows,
        # without allowing duplicate entrants in either simultaneous field.
        players = list(dict.fromkeys([*(pid for pid in previous if pid in players), *players]))
        fields = {}
        for case, entity in self.members():
            eid = case.edition_id
            selected, players = players[:case.entrants], players[case.entrants:]
            assert len(selected) == case.entrants
            tour.step("create-edition", f"approve-{eid}", data={
                "schema_version": f"native_qmain_adoption.v{entity['entity_schema_version']}",
                "edition_id": eid, "player_ids": selected,
            })
            tour.save()
            fields[eid] = selected
        return fields


    def play(self, tour):
        """Play and confirm an approved window, returning complete match summaries."""
        played = {}
        source = {member.edition_id: (member, entity) for member, entity in self.members()}
        for week in sorted({entity["payload"]["week"]["week"] for _, entity in source.values()}):
            view = advance_to(tour, self.season, week)
            assert view["state"]["week"]["week"] == week
            expected = {}
            for eid, (member, entity) in source.items():
                raw = entity["payload"]
                q_week = raw.get("qualification_week", raw["week"])["week"]
                main_week = raw["week"]["week"]
                q, main = member.rounds
                for weeks, slots, counts in ((q_week, raw["qualification_slots"], q), (main_week, raw["main_slots"], main)):
                    if week == weeks:
                        for slot, count in zip(slots, counts, strict=True):
                            expected.setdefault(slot, {})[eid] = count
            for slot, counts in sorted(expected.items()):
                due = tour.view()["next_slot"]
                assert due["number"] == slot and not due["conflicts"]
                assert len(due["matches"]) == sum(counts.values())
                assert {eid: sum(row["edition_id"] == eid for row in due["matches"]) for eid in counts} == counts
                result = tour.step("next-slot", f"s{self.season + 1}-w{week:02d}-slot{slot}")
                assert set(result["match_ids"]) == {row["match_id"] for row in due["matches"]}
            complete = tour.save()
            for eid, (member, entity) in source.items():
                if entity["payload"]["week"]["week"] != week:
                    continue
                matches = complete["edition_evidence"][eid]["matches"]
                assert len(matches) == sum(map(sum, member.rounds))
                assert all(r["rally_count"] for r in matches)
                played[eid] = matches
                tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
                tour.save()
        return played


def advance_to(tour, season, week, view=None):
    """Advance the actual native calendar, including immutable Save at every week."""
    view = tour.view() if view is None else view
    expected = (season, week)
    for _ in range(110):
        position = view["state"]["week"]
        current = (position["season_index"], position["week"])
        if current == expected:
            return view
        assert current < expected
        year, cursor = current
        action = "season-transition" if cursor == 52 else "transition"
        tour.step(action, f"advance-{year}-{cursor}")
        view = tour.save()
    raise AssertionError(f"Native campaign never reached {expected}")

WINDOWS = (
    Window(0, 4, "same-week-standard.v1"),
    Window(0, 12, "shared-qualification.v1"),
    Window(0, 28, "shared-qualification-main.v1"),
    Window(0, 52, "same-week-padded.v1"),
)


@dataclass(frozen=True)
class ReviewedCampaign:
    population: int = 64
    windows: tuple[Window, ...] = WINDOWS
    seasons: int = 2

    @property
    def scenario(self):
        return NativeScenario(name="Reviewed synthetic W52 template campaign", population=self.population,
                              seasons=self.seasons)

    def category(self):
        entities = [entity for window in self.windows for _, entity in window.members()]
        calendar = self.scenario.calendar
        for entity in entities:
            payload = entity["payload"]
            for key in ("week", "announcement_week", "qualification_week"):
                if key in payload:
                    payload[key] = {**payload[key], "calendar": calendar}
        return {
            "schema_version": 1, "package_type": "Category", "package_id": "generated-reviewed-w52-campaign",
            "source_version": 1, "provenance": {"purpose": "Generated Q/Main tests only; no historical tournament data"},
            "explicit_scope": [SCOPE], "entities": list(reversed(entities)),
        }

    def _check_preview_edition(self, admitted):
        assert admitted["schema_version"] == "native_qmain_reviewed_campaign_source.v1"
        assert [group["template"] for group in admitted["groups"]] == [w.template for w in self.windows]
        assert [group["review_week"]["week"] for group in admitted["groups"]] == [w.week - 2 for w in self.windows]

    create = CompositionCase.create
