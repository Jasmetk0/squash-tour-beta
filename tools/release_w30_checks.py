"""Sporting and materialized-history checks for the W30 evidence contract."""
from __future__ import annotations

from tools.release_w30_evidence import (
    list_value, object_value, positive_integer, require, text_value, week_value,
)


class W30Sporting:
    def __init__(self, evidence):
        self.e = evidence
        self.ids = evidence.identities

    def validate(self) -> None:
        self.opening()
        self.cup()
        self.replays()

    def opening(self) -> None:
        played = self.e.role("opening_played")
        bracket = object_value(played.get("knockout"), "Missing actual opening knockout")
        week_value(bracket.get("week"), (0, 1))
        self.matches = list_value(bracket.get("matches"), "Missing actual opening matches")
        require(len(self.matches) == 3, "Four-player knockout must contain three played matches")
        self.rallies = []
        identities = []
        for match in self.matches:
            result = self.opening_match(object_value(match, "Missing opening match"))
            identities.append(result["match_id"])
        require([match.get("round") for match in self.matches]
                == ["semifinal_1", "semifinal_2", "final"], "Opening bracket rounds differ")
        require([match.get("slot") for match in self.matches] == [1, 1, 2],
                "Opening bracket slots differ")
        finalists = {match["result"]["winner_player_id"] for match in self.matches[:2]}
        final = self.matches[-1]["result"]
        require(finalists == {final["winner_player_id"], final["loser_player_id"]},
                "Opening final did not use the actual semifinal winners")
        require(len(set(identities)) == 3, "Opening match identities are repeated")
        route = self.e.authority + "/calendar-opening-knockout/simulate"
        capture = self.e.trace.find(played, ("POST", route, 201, 0))
        command = object_value(capture.get("request"), "Missing opening match command")
        for key in ("command_id", "match_id", "seed"):
            require(command.get(key) == self.e.fixture["opening"][key], "Opening input differs")
        require(self.ids["opening_match_id"] == self.e.fixture["opening"]["match_id"],
                "Opening replay identity differs from input")
        self.opening_players(command)

    def opening_players(self, command: dict) -> None:
        population = set(self.e.report["configuration"]["player_ids"])
        entrants = list_value(command.get("entrant_ids"), "Missing actual opening entrants")
        require(len(entrants) == 4 and len(set(entrants)) == 4, "Opening entrants must be four distinct players")
        require(set(entrants) == population, "Opening entrants differ from the actual population")
        opponents = [
            match["result"][key] for match in self.matches[:2]
            for key in ("winner_player_id", "loser_player_id")
        ]
        require(len(set(opponents)) == 4, "Opening semifinals repeat an opponent")
        require(set(opponents) == population, "Opening semifinals differ from the actual population")

    def opening_match(self, match: dict) -> dict:
        result = object_value(match.get("result"), "Missing actual MatchEngine result")
        require(text_value(result.get("match_id")), "Actual match omits identity")
        context = object_value(match.get("input_context"), "Missing actual match input")
        opponents = set()
        for key in ("player_a", "player_b"):
            runtime = object_value(context.get(key), "Missing played opponent context")
            player = object_value(runtime.get("player"), "Missing played player")
            opponents.add(player.get("player_id"))
        require(len(opponents) == 2, "Opening match repeats one player")
        require(all(text_value(value) for value in opponents), "Missing opening opponent identity")
        require({result.get("winner_player_id"), result.get("loser_player_id")} == opponents,
                "Opening result differs from the actual input opponents")
        rally_log = object_value(result.get("rally_log"), "Missing authoritative rally log")
        events = list_value(rally_log.get("events"), "Missing actual rally events")
        require(len(events) > 20, "A counter cannot replace actual MatchEngine rally events")
        require(all(isinstance(event, dict) and event for event in events), "Fake rally event evidence")
        self.rallies.append(len(events))
        return result

    def cup(self) -> None:
        cup = object_value(self.e.fixture.get("cup"), "Missing reviewed cup input")
        require((cup.get("edition_id"), cup.get("week"), cup.get("main_entrant_count"))
                == (self.ids["cup_edition_id"], 29, 4), "Wrong late W30 cup")
        require(cup.get("ranked") is True, "Late W30 cup must publish actual points")
        require(cup.get("validity_weeks") == 30, "Cup points use a different calendar")
        view = self.e.inspection(self.e.role("cup_inspection"), (0, 29))
        self.e.trace.find(view, ("GET", self.e.tour, 200, 0))
        edition = object_value(view.get("edition_evidence"), "Missing played cup evidence")
        edition = object_value(edition.get(self.ids["cup_edition_id"]), "Missing named played cup")
        matches = list_value(edition.get("matches"), "Missing actual cup matches")
        require(len(matches) == 3, "Late cup did not play its three matches")
        for match in matches:
            self.cup_match(object_value(match, "Malformed played cup match"))
        require(len({match["match_id"] for match in matches}) == 3, "Cup repeats match identities")
        self.final_match = next(
            (match for match in matches if match["match_id"] == self.ids["cup_edition_id"] + ":final"),
            None,
        )
        require(self.final_match is not None, "Actual cup final is missing")
        self.cup_bracket(matches)
        results = list_value(edition.get("results"), "Missing confirmed cup awards")
        require(sorted(row.get("main_points", -1) for row in results) == [30, 30, 60, 100],
                "Confirmed cup awards differ from actual four-player results")
        awards = {row.get("player_id"): row["main_points"] for row in results}
        require(len(awards) == 4 and all(text_value(key) for key in awards), "Cup awards repeat players")
        require(set(awards) == set(self.e.report["configuration"]["player_ids"]),
                "Cup awards belong to another population")
        require(awards.get(self.final_match["winner_player_id"]) == 100, "Cup champion award differs")
        self.e.cup_awards = awards
        self.e.cup_winner = self.final_match["winner_player_id"]

    def cup_match(self, match: dict) -> None:
        require(text_value(match.get("match_id")), "Cup match omits identity")
        require(positive_integer(match.get("rally_count")), "Cup result has no played rallies")
        opponents = {match.get("player_a_id"), match.get("player_b_id")}
        require(len(opponents) == 2, "Cup match repeats one player")
        require(all(text_value(value) for value in opponents), "Cup player identity is missing")
        require(match.get("winner_player_id") in opponents, "Cup winner is outside the match")
        require(opponents <= set(self.e.report["configuration"]["player_ids"]),
                "Cup opponent is outside the actual population")

    def cup_bracket(self, matches: list) -> None:
        semifinals = [match for match in matches if match["match_id"] != self.final_match["match_id"]]
        opponents = [match[key] for match in semifinals for key in ("player_a_id", "player_b_id")]
        require(len(set(opponents)) == 4, "Cup semifinals repeat an opponent")
        require(set(opponents) == set(self.e.report["configuration"]["player_ids"]),
                "Cup semifinals differ from the actual population")
        finalists = {match["winner_player_id"] for match in semifinals}
        require(finalists == {self.final_match["player_a_id"], self.final_match["player_b_id"]},
                "Cup final did not use the actual semifinal winners")

    def replays(self) -> None:
        for prefix, before_phase in (("w30_", 0), ("", 1)):
            opening = self.equal_replay(prefix, "opening", before_phase)
            require(opening.get("exact_replay") is True, "Opening was not exactly replayed")
            require(opening.get("rally_counts") == self.rallies, "Opening replay changed actual rallies")
            require(opening.get("winner_player_id") == self.matches[-1]["result"]["winner_player_id"],
                    "Opening replay changed its winner")
            final = self.equal_replay(prefix, "cup", before_phase)
            require(final.get("exact_replay") is True, "Late cup was not exactly replayed")
            for key in ("match_id", "winner_player_id", "rally_count"):
                require(final.get(key) == self.final_match[key], "Cup replay changed actual match evidence")

    def equal_replay(self, prefix: str, kind: str, phase: int) -> dict:
        before = self.e.role(prefix + kind + "_replay_before")
        after = self.e.role(prefix + kind + "_replay_after")
        require(before == after, "Restart changed exact historical replay")
        if kind == "opening":
            route = self.e.authority + "/calendar-opening-knockout/" + self.ids["opening_match_id"] + "/replay"
        else:
            route = self.e.authority + "/calendar-continuation/" + self.ids["cup_edition_id"] + ":final/replay"
        self.e.trace.find(before, ("GET", route, 200, phase))
        self.e.trace.find(after, ("GET", route, 200, phase + 1))
        return after


class W30History:
    def __init__(self, evidence):
        self.e = evidence
        self.ids = evidence.identities
        self.summaries = {}

    def validate(self) -> None:
        for prefix, phase in (("w30_", 0), ("", 1)):
            target = self.ids["w30_revision_id"] if prefix else self.ids["saved_revision_id"]
            self.lineage(prefix, phase, target)
            self.initial(prefix, phase)
            self.materialized(prefix, phase, target)
        self.adoption()
        self.opening()
        self.old_w30()

    def lineage(self, prefix: str, phase: int, target: str) -> None:
        before = self.e.role(prefix + "history_before")
        after = self.e.role(prefix + "history_after")
        require(before == after, "Restart changed the complete Saved lineage")
        self.e.owned(after)
        require(after.get("saved_head_revision_id") == target, "History belongs to another Saved HEAD")
        revisions = list_value(after.get("saved_revisions"), "Missing complete Saved lineage")
        require(after.get("has_more_older") is False, "Historical proof was truncated by pagination")
        require(after.get("total_count") == len(revisions), "Historical proof omits saved revisions")
        identities = [row.get("revision_id") for row in revisions]
        require(len(identities) == len(set(identities)), "Historical lineage repeats a revision")
        require(bool(identities) and identities[-1] == target, "Saved lineage omits its current HEAD")
        required = {self.ids["initial_revision_id"], self.ids["opening_revision_id"],
                    self.e.role("adopted_saved")["revision_id"]}
        required.update(self.e.saved_ids[:-1] if prefix else self.e.saved_ids)
        require(required <= set(identities), "Saved lineage omits an observed explicit Save")
        parent = None
        for row in revisions:
            require(row.get("parent_revision_id") == parent, "Historical parent chain was crossed")
            parent = row["revision_id"]
            self.summaries[parent] = row
        route = self.e.history_path + "?limit=200"
        self.e.trace.find(before, ("GET", route, 200, phase))
        self.e.trace.find(after, ("GET", route, 200, phase + 1))

    def initial(self, prefix: str, phase: int) -> None:
        before = self.e.role(prefix + "initial_before")
        after = self.e.role(prefix + "initial_after")
        require(immutable(before) == immutable(after), "Restart rewrote initial immutable history")
        require(immutable(after) == immutable(self.e.role("initial_created")),
                "Later history changed the originally created empty Saved revision")
        payload = self.revision(after, self.ids["initial_revision_id"])
        require(after.get("parent_revision_id", "missing") is None, "Initial Save is not parentless")
        require(payload.get("content") == {}, "Initial Run did not begin empty")
        route = self.e.history_path + "/" + self.ids["initial_revision_id"]
        self.e.trace.find(before, ("GET", route, 200, phase))
        self.e.trace.find(after, ("GET", route, 200, phase + 1))

    def materialized(self, prefix: str, phase: int, target: str) -> None:
        before = self.e.role(prefix + "saved_before")
        after = self.e.role(prefix + "saved_after")
        require(before == after, "Restart changed materialized Saved authority")
        payload = self.revision(after, target)
        content = object_value(payload.get("content"), "Saved evidence contains only an envelope")
        position = (0, 30) if prefix else (1, 1)
        for key in ("calendar_tour_authority", "calendar_player_sporting_checkpoint"):
            component = object_value(content.get(key), "Missing materialized Saved component: " + key)
            state = object_value(component.get("state"), "Materialized component lacks actual state")
            week_value(state.get("week"), position)
        self.policy(content)
        route = self.e.history_path + "/" + target
        self.e.trace.find(before, ("GET", route, 200, phase))
        self.e.trace.find(after, ("GET", route, 200, phase + 1))

    def revision(self, detail: dict, revision_id: str) -> dict:
        self.e.owned(detail)
        require(detail.get("revision_id") == revision_id, "Saved detail belongs to another revision")
        require(text_value(detail.get("content_hash")), "Saved detail omits authenticated content hash")
        require(detail.get("content_hash") == self.summaries[revision_id].get("content_hash"),
                "Materialized Saved hash differs from authenticated lineage")
        payload = object_value(detail.get("payload"), "Missing materialized Saved payload")
        run = object_value(payload.get("run"), "Saved payload omits Run owner")
        branch = object_value(payload.get("branch"), "Saved payload omits Branch owner")
        require((run.get("run_id"), branch.get("branch_id"))
                == (self.ids["run_id"], self.ids["branch_id"]), "Materialized Saved owner differs")
        return payload

    def adoption(self) -> None:
        detail = self.e.role("adopted_saved")
        payload = self.revision(detail, detail.get("revision_id"))
        content = object_value(payload.get("content"), "Missing adopted Saved content")
        self.policy(content)
        state = content["initial_world"]["state"]
        configuration = self.e.report["configuration"]
        require(configuration.get("lifecycle") == content["player_lifecycle"],
                "Configured lifecycle differs from effective adopted policy")
        turn_pro = object_value(state.get("initial_turn_pro"), "Missing current Turn Pro entry")
        require(turn_pro == configuration.get("initial_turn_pro"), "Configured Turn Pro differs")
        require((turn_pro.get("schema_version"), turn_pro.get("seed")) == ("initial_turn_pro.v2", 802),
                "Adoption did not use the reviewed v87 entry")
        players = list_value(state.get("players"), "Missing four actual generated players")
        ids = [player["player_id"] for player in players]
        require(len(set(ids)) == 4, "Adoption did not materialize four distinct players")
        require(configuration.get("player_ids") == ids, "Configured player identities differ")
        professionals = list_value(turn_pro.get("professional_player_ids"), "Missing entry decisions")
        require(set(professionals) <= set(ids), "Turn Pro refers to another population")
        require(len(set(professionals)) == len(professionals), "Turn Pro repeats a player")
        require(configuration.get("opening_professional_count") == len(professionals),
                "Opening professional count differs from actual entry evidence")
        require(configuration.get("generation") == self.e.fixture["generation"],
                "Effective generation differs from input")
        self.adoption_http(detail, content["initial_world"])

    def adoption_http(self, detail: dict, initial: dict) -> None:
        run, branch = self.ids["run_id"], self.ids["branch_id"]
        base = f"/admin/players/runs/{run}/branches/{branch}/initial-world/calendar-adoption"
        preview = self.e.trace.one(("POST", base + "/preview", 200, 0))
        submitted = object_value(preview.get("request"), "Missing actual adoption preview input")
        for key in ("generation", "lifecycle_policy"):
            require(submitted.get(key) == self.e.fixture[key], "Actual adoption input differs: " + key)
        require(submitted.get("expected_package_fingerprint") == self.e.role("world_snapshot").get("fingerprint"),
                "Adoption reviewed a different copied World")
        reviewed = object_value(preview.get("response"), "Missing adoption preview response")
        commit = self.e.trace.one(("POST", base, 201, 0))
        require(commit["index"] > preview["index"], "Adoption preceded its review")
        command = object_value(commit.get("request"), "Missing actual adoption confirmation")
        require(command.get("review") == submitted, "Adoption confirmation changed the reviewed input")
        require(command.get("expected_initial_world_fingerprint") == reviewed.get("initial_world_fingerprint"),
                "Adoption confirmation changed the preview fingerprint")
        require(text_value(reviewed.get("initial_world_fingerprint")), "Adoption preview has no fingerprint")
        adopted = object_value(commit.get("response"), "Missing actual adoption result")
        for key in ("state", "fingerprint"):
            require(adopted.get(key) == initial.get(key), "Materialized adoption differs from actual HTTP result")
        route = self.e.history_path + "/" + detail["revision_id"]
        self.e.trace.find(detail, ("GET", route, 200, 0), commit["index"] + 1)

    def policy(self, content: dict) -> None:
        expected = self.e.fixture["lifecycle_policy"]
        initial = object_value(content.get("initial_world"), "Missing preserved initial World")
        state = object_value(initial.get("state"), "Missing materialized initial World state")
        require(state.get("lifecycle_policy") == expected, "Saved World uses a different lifecycle policy")
        component = object_value(content.get("player_lifecycle"), "Missing Saved lifecycle authority")
        states = list_value(component.get("states"), "Missing materialized lifecycle states")
        require(bool(states), "Saved lifecycle has no effective states")
        for value in states:
            value = object_value(value, "Malformed materialized lifecycle state")
            require(value.get("policy") == expected, "Saved lifecycle bypassed current v87 policy")

    def opening(self) -> None:
        before = self.e.role("opening_revision_before")
        after = self.e.role("opening_revision_after")
        require(immutable(before) == immutable(after), "Later work changed original sporting Saved")
        payload = self.revision(after, self.ids["opening_revision_id"])
        content = object_value(payload.get("content"), "Missing historical sporting payload")
        component = object_value(content.get("calendar_standalone_match"), "Opening Saved omits actual sport")
        require(component.get("state") == self.e.role("opening_played")["knockout"],
                "Opening Saved differs from the actual played matches")
        self.policy(content)
        route = self.e.history_path + "/" + self.ids["opening_revision_id"]
        self.e.trace.find(before, ("GET", route, 200, 0))
        self.e.trace.find(after, ("GET", route, 200, 2))

    def old_w30(self) -> None:
        old = self.e.role("w30_saved_final")
        require(immutable(old) == immutable(self.e.role("w30_saved_before")),
                "Season Transition changed its historical W30 Saved source")
        self.revision(old, self.ids["w30_revision_id"])
        route = self.e.history_path + "/" + self.ids["w30_revision_id"]
        self.e.trace.find(old, ("GET", route, 200, 2))


def immutable(value: dict) -> dict:
    return {key: item for key, item in value.items() if key != "is_branch_head"}
