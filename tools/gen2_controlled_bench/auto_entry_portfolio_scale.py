"""Drive and witness owned synthetic automatic Entry portfolio through live native Tour HTTP."""

import json
from collections import Counter

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.support.gen2_http import call, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import same_sporting_state

from .auto_entry_portfolio_fixture import (
    SCHEMA,
    cases_for,
    signed_outcomes,
    stagger_simulation_slots,
)


def create_portfolio(directory, population, cases, *, availability_policy=None, seasons=2):
    # This imports the actual product validator instead of emulating admission
    # when the runtime is not yet available.
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        SCOPE,
        PortfolioEdition,
    )

    scenario = NativeScenario(population=population, seasons=seasons)
    clock = RunCalendar.from_metadata(scenario.calendar)
    source = directory / "portfolio.json"
    entities = []
    for case in cases:
        payload = case.product_spec(clock).model_dump(mode="json")
        payload.update(schema_version=SCOPE, decision_slots_per_week=2)
        if "site_id" in PortfolioEdition.model_fields:
            payload["site_id"] = "generated-common-site"
        if availability_policy is not None:
            payload["availability_policy"] = availability_policy
        PortfolioEdition.model_validate_json(json.dumps(payload))
        entities.append({"source_entity_id": case.edition_id, "entity_kind": SCOPE,
                         "entity_schema_version": 1, "scope": SCOPE, "payload": payload})
    source.write_text(json.dumps({
        "schema_version": 1, "package_type": "Category", "package_id": "generated-automatic-portfolio-scale",
        "source_version": 1, "explicit_scope": [SCOPE], "entities": entities,
        "provenance": {"purpose": "Generated automatic Entry scale only; no private or historical source data"},
    }), encoding="utf-8")
    database = directory / "career.sqlite"
    args = ("create", database, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", population, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", seasons)
    review = run_cli(*args)
    return NativeCareer(database, run_cli(*args, "--confirm", review["preview_fingerprint"]))


class Proof:
    def __init__(self, *, reuse_saved_view=False, season_index=0, first_retry_stage="schedule"):
        self.season_index = season_index
        self.first_retry_stage = first_retry_stage
        self.reuse_saved_view = reuse_saved_view
        self.adopted = {}
        self.latest_applications = {}
        self.validated_origins = set()
        self.rankings = {}
        self.actions = Counter()
        self.public = set()
        self.published = None
        self.retry_checked = False

    def review(self, tour, saved, action, command_id, *, edition_id=None, data=None):
        if not self.reuse_saved_view:
            return tour.review(action, command_id, edition_id=edition_id, data=data)
        assert saved["saved"]
        command = {
            "action": action, "command_id": command_id, "edition_id": edition_id, "seed": 231,
            "expected_saved_head": saved["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": saved["checkpoint_fingerprint"],
            "expected_tour_fingerprint": saved["tour_fingerprint"],
            "operator_label": "Admin",
            "audit_reason": "Reviewed actual configured native Tour operation",
            "data": data or {},
        }
        preview = call("POST", tour.url + "/preview", 200, command)
        assert tour.view() == saved
        return {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                "explicit_confirmation": True}

    def execute(self, tour, saved, reviewed):
        return tour.execute(reviewed)

    def step(self, tour, saved, action, command_id, *, edition_id=None):
        reviewed = self.review(tour, saved, action, command_id, edition_id=edition_id)
        return self.execute(tour, saved, reviewed)

    def entry(self, tour, saved, pending):
        data = pending["data"]
        # Never pass player IDs, projections, priorities, travel or a sanction.
        assert data.keys() == {"schema_version", "stage", "ordinal", "edition_id"}
        assert data["schema_version"] == SCHEMA and data["stage"] == pending["stage"]
        reviewed = self.review(tour, saved, "resolve-live-entry", pending["command_id"], data=data)
        reply = self.execute(tour, saved, reviewed)
        entry = reply["entry"]
        assert entry["stage"] == data["stage"]
        if not self.retry_checked:
            assert entry["stage"] == self.first_retry_stage and tour.execute(reviewed) == reply
            self.retry_checked = True
        if entry["stage"] == "decide":
            for eid, ranking in entry["rankings"].items():
                assert self.rankings.setdefault(eid, ranking) == ranking
            self.latest_applications = {(app["player_id"], app["edition_id"]): app for app in entry[
                "portfolio_result"]["applications"]}
            for row in entry["resolution"]["validations"]:
                assert row["outcome"] == "valid"
                self.validated_origins.add((row["player_id"], row["event_id"], entry["week"], entry["ordinal"]))
        elif entry["stage"] == "draw":
            eid = data["edition_id"]
            assert entry["edition_id"] == eid and eid not in self.adopted
            assert entry["ranking"] == self.rankings[eid]
            assert entry["outcome"] == "drawn", (eid, entry["outcome"])
            field = reply["approved_field"]
            ids = field["direct_main_player_ids"] + field["qualification_player_ids"]
            for pid in ids:
                app = self.latest_applications[pid, eid]
                assert app["status"] == "confirmed"
                assert (pid, eid, *app["origin_position"]) in self.validated_origins
            self.adopted[eid] = set(ids)
        self.observe_signed_entry(entry)
        self.actions[entry["stage"]] += 1
        saved = tour.save()
        self.observe_saved_entry(saved, entry)
        return saved

    def observe_signed_entry(self, entry):
        """Optional independent witness on the authorized Execute receipt."""

    def observe_saved_entry(self, view, entry):
        """Optional independent witness after the same receipt is clean Saved."""

    def drive(self, tour, target_week, *, close_target=False):
        view = tour.view()
        command_scope = f"s{self.season_index + 1}-" if self.season_index else ""
        for _ in range(250):
            assert view["state"]["week"]["season_index"] == self.season_index
            week = view["state"]["week"]["week"]
            event = view["state"]["transitions"][-1].get("public_event") if view["state"]["transitions"] else None
            if event:
                self.public.update(event["announced_edition_ids"])
            if week == target_week and not close_target:
                return view
            assert week <= target_week and view["saved"]
            last_week = week == view["state"]["week"]["calendar"]["weeks_per_year"]
            blockers = view["season_transition_blockers" if last_week else "transition_blockers"]
            if pending := view.get("pending_auto_entry"):
                view = self.entry(tour, view, pending)
            elif slot := view.get("next_slot"):
                assert not slot["conflicts"] and not slot["blockers"]
                self.step(tour, view, "next-slot", f"portfolio-play-{command_scope}w{week}-slot-{slot['number']}")
                self.actions["simulated_slots"] += 1
                view = tour.save()
            elif blockers:
                tag = "edition_not_terminal:"
                assert all(item.startswith(tag) for item in blockers), blockers
                edition = min(item[len(tag):] for item in blockers)
                self.step(tour, view, "confirm-result", f"portfolio-publish-{edition}", edition_id=edition)
                self.actions["confirmed_results"] += 1
                view = tour.save()
            elif week == target_week and close_target:
                return view
            else:
                assert not last_week, "Season rollover must be performed explicitly"
                self.step(tour, view, "transition", f"portfolio-transition-after-{command_scope}w{week}")
                self.actions["week_transitions"] += 1
                view = tour.save()
        raise RuntimeError("Generated portfolio exceeded its bounded command budget")

    def sporting_evidence(self, view, cases, *, retired=frozenset(), expected_public=None):
        expected_ids = {case.edition_id for case in cases}
        announced = expected_ids if expected_public is None else set(expected_public)
        assert expected_ids <= announced
        assert self.retry_checked and self.public == announced and self.adopted.keys() == expected_ids
        awards = {(row["player_id"], award["edition_id"]): (award["qualification_points"], award["main_points"])
                  for row in view["state"]["rankings"][-1]["rows"] for award in row["counted_results"]}
        edition_evidence = view["edition_evidence"]
        assert edition_evidence.keys() == expected_ids
        for eid, value in edition_evidence.items():
            assert {a["player_id"] for a in value["results"]} == self.adopted[eid]
        return signed_outcomes(cases, edition_evidence, awards, retired=retired)


def run_portfolio(directory, players, emit):
    # Reuse the exact independent checksum and replay contract.
    from .auto_entry_scale import checkpoint, replay

    cases = stagger_simulation_slots(cases_for(players))
    career = create_portfolio(directory, players, cases)
    emit("created", population=players, edition_count=len(cases), **checkpoint(career))
    proof = Proof()
    # Close between Entry's Main and Qualification to prove signed state
    # progression after a process restart, and at each completed season window.
    checkpoint_weeks = [5, *sorted({case.play_week + 1 for case in cases})]
    for target in checkpoint_weeks:
        with career.serve() as tour:
            proof.published = proof.drive(tour, target)
        emit("saved_milestone", week=target, actions=dict(proof.actions), **checkpoint(career))
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == proof.published["saved_head_revision_id"]
        same_sporting_state(reopened, proof.published)
        evidence = proof.sporting_evidence(reopened, cases)
    before = checkpoint(career)
    emit("cold_reopened", **before, **evidence)
    emit("independent_replay", **replay(career, before))
    return before
