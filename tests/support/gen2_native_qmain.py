"""Authored neutral Q/Main inputs and reusable real-native creation fixtures."""

import json
import subprocess
import sys
from contextlib import closing
from hashlib import sha256
from dataclasses import dataclass

from tests.support.gen2_http import invoke, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario

SCOPE = "native_qmain_edition"
KIND = "native_qmain_edition.v2"
ADOPTION = "native_qmain_adoption.v2"


@dataclass(frozen=True)
class CompositionCase:
    edition_id: str
    main: int = 8
    qualification: int = 4
    qualifier_spots: int = 2
    population: int = 16
    width: int = 52
    offset: int = 1
    main_seed_count: int | None = None

    @property
    def entrants(self):
        return self.main + self.qualification - self.qualifier_spots

    @property
    def rounds(self):
        sections = self.qualification // self.qualifier_spots
        return (
            tuple(self.qualification >> n for n in range(1, sections.bit_length())),
            tuple(self.main >> n for n in range(1, self.main.bit_length())),
        )

    @property
    def points(self):
        table = {
            "champion": 100, "finalist": 60, "semifinal": 30,
            "qualification_winner": 7, "qualification_final": 2,
        }
        if self.main == 8:
            table["quarterfinal"] = 15
        if len(self.rounds[0]) > 1:
            table["qualification_semifinal"] = 1
        return table

    @property
    def scenario(self):
        return NativeScenario(name=self.edition_id, population=self.population,
                              width=self.width, offset=self.offset)

    def category(self):
        clock = self.scenario.calendar
        q, main = self.rounds
        return {
            "schema_version": 1,
            "package_type": "Category",
            "package_id": f"generated-{self.edition_id}",
            "source_version": 1,
            "provenance": {"purpose": "Authored local composition fixtures; no historical source data"},
            "explicit_scope": [SCOPE],
            "entities": [{
                "source_entity_id": self.edition_id,
                "entity_kind": KIND,
                "entity_schema_version": 2,
                "scope": SCOPE,
                "payload": {
                    "schema_version": KIND,
                    "edition_id": self.edition_id,
                    "name": f"Generated {self.edition_id}",
                    "week": {"calendar": clock, "season_index": 0, "week": 4},
                    "announcement_week": {"calendar": clock, "season_index": 0, "week": 3},
                    "seed": 891,
                    "qualification_slots": list(range(1, 1 + len(q))),
                    "main_slots": list(range(1 + len(q), 1 + len(q) + len(main))),
                    "geometry": {
                        "main_entrants": self.main,
                        "qualification_entrants": self.qualification,
                        "qualifier_spots": self.qualifier_spots,
                        **({"main_seed_count": self.main_seed_count}
                           if self.main_seed_count is not None else {}),
                    },
                    "point_table": self.points,
                },
            }],
        }

    def _check_preview_edition(self, admitted):
        assert admitted["edition_id"] == self.edition_id

    def create(self, directory, *, confirm_changed_source=False):
        scenario = self.scenario
        path, source = directory / "career.sqlite", directory / "neutral-edition.json"
        doc = self.category()
        official = json.dumps(doc, sort_keys=True)
        with source.open("x", encoding="utf-8") as output:
            output.write(official)
        command = (
            "create", path, "--name", scenario.name, "--world", "official_fax_world",
            "--players", scenario.population, "--seed", scenario.seed, "--year", scenario.year,
            "--weeks", scenario.width, "--offset", scenario.offset, "--seasons", scenario.seasons,
            "--edition-package", source,
        )
        preview = run_cli(*command)
        assert preview["preview_only"] and not any(directory.glob("career.sqlite*"))
        self._check_preview_edition(preview["edition_package"])
        assert preview["edition_package"]["package_id"] == doc["package_id"]
        if confirm_changed_source:
            doc["entities"][0]["payload"]["seed"] += 1
            source.write_text(json.dumps(doc, sort_keys=True), encoding="utf-8")
            reject = subprocess.run(
                invoke(*command, "--confirm", preview["preview_fingerprint"]),
                capture_output=True, text=True, timeout=120,
            )
            assert reject.returncode and "Creation inputs changed" in reject.stderr
            assert not any(directory.glob("career.sqlite*"))
            source.write_text(official, encoding="utf-8")
        opening = run_cli(*command, "--confirm", preview["preview_fingerprint"])
        assert opening == {**preview, "preview_only": False, "root": opening["root"]}
        return NativeCareer(path, opening)



@dataclass(frozen=True)
class PaddedCompositionCase(CompositionCase):
    main: int = 13
    qualification: int = 12
    qualifier_spots: int = 4
    population: int = 40
    main_seed_count: int | None = 4
    play_week: int = 52

    @property
    def rounds(self):
        # Three real players in each of four physical 4-place Q sections.
        # 13 real Main entrants in 16 positions; no MatchEngine record for BYEs.
        return (4, 4), (5, 4, 2, 1)

    @property
    def points(self):
        return {**super().points, "quarterfinal": 15, "round_of_16": 8}

    def category(self):
        doc = super().category()
        entity, = doc["entities"]
        entity.update(entity_kind="native_qmain_edition.v4", entity_schema_version=4)
        entity["payload"].update(schema_version="native_qmain_edition.v4")
        entity["payload"]["week"]["week"] = self.play_week
        entity["payload"]["announcement_week"]["week"] = self.play_week - 1
        return doc


@dataclass(frozen=True)
class PaddedPairCase(PaddedCompositionCase):
    """Reusable synthetic 40-match simultaneous-slot acceptance/load case."""

    population: int = 80
    play_week: int = 4

    @property
    def edition_ids(self):
        return self.edition_id + "-alpha", self.edition_id + "-beta"

    def category(self):
        scope = "native_qmain_padded_pair.v1"
        source = super().category()
        entities = []
        for ordinal, eid in enumerate(self.edition_ids):
            member = PaddedCompositionCase(
                eid, population=self.population, width=self.width, offset=self.offset, play_week=self.play_week,
            ).category()["entities"][0]
            member["scope"] = scope
            member["payload"]["seed"] += ordinal
            entities.append(member)
        return {**source, "explicit_scope": [scope], "entities": entities}

    def _check_preview_edition(self, admitted):
        assert admitted["schema_version"] == "native_qmain_padded_pair_source.v1"
        assert tuple(e["edition_id"] for e in admitted["editions"]) == self.edition_ids

    def intent(self, event, players):
        return {"schema_version": "native_qmain_adoption.v4", "edition_id": event, "player_ids": players}

    def review_fields(self, view):
        assert view["state"]["week"]["week"] == self.play_week - 2
        players = published_professionals(view)
        assert len(players) >= 2 * self.entrants
        return {eid: players[i * self.entrants:(i + 1) * self.entrants] for i, eid in enumerate(self.edition_ids)}

    def approve(self, tour):
        fields = self.review_fields(tour.view())
        for eid, entrants in fields.items():
            tour.step("create-edition", f"approve-{eid}", data=self.intent(eid, entrants))
            tour.save()
        return fields

    def play(self, tour, *, first_slot=1, last_slot=6):
        """Play full physical slots through the actual Tour entry point."""
        counts = (*self.rounds[0], *self.rounds[1])
        frozen = {}
        for slot in range(first_slot, last_slot + 1):
            view = tour.view()
            assert view["state"]["week"]["week"] == self.play_week
            due = view["next_slot"]
            assert due["number"] == slot and not due["conflicts"]
            matches = due["matches"]
            assert len(matches) == len(self.edition_ids) * counts[slot - 1]
            assert all(sum(m["edition_id"] == eid for m in matches) == counts[slot - 1] for eid in self.edition_ids)
            done = tour.step("next-slot", f"padded-pair-slot-{slot}")
            assert set(done["match_ids"]) == {m["match_id"] for m in matches}
            frozen[slot] = tuple(matches)
        return frozen

def published_professionals(view):
    """Eligible candidates come from the actual current published ranking."""
    active = {p["player_id"] for p in view["players"] if p["status"] == "active"}
    ranking = view["state"]["rankings"][-1]
    return [row["player_id"] for row in ranking["rows"] if row["player_id"] in active]


def players_in(matches):
    return {player for m in matches for player in (m["player_a_id"], m["player_b_id"])}


def same_sporting_state(actual, expected):
    for field in ("state", "checkpoint_fingerprint", "tour_fingerprint", "players",
                  "edition_evidence", "contributions"):
        assert actual[field] == expected[field], field


def complete_match_hashes(career, head, match_ids, *, branch=None, timeout=120):
    """Cold separate-process inspection of full match records in a generated store."""
    assert match_ids and len(set(match_ids)) == len(match_ids)
    answer = subprocess.run(
        [sys.executable, "-m", __name__, str(career.database), career.run, branch or career.source,
         head, *match_ids],
        text=True, capture_output=True, check=True, timeout=timeout,
    )
    return json.loads(answer.stdout)


def _audit_records(path, run, branch, expected_head, *ids):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(path, run_id=run)) as store:
        owned_head = store.branch_head(run, branch)
        header = store.read_header(run, *owned_head)
        sporting_branch = header.get("sporting_branch_id", branch)
        with closing(L5Runtime.open(store, run, sporting_branch, pointer=branch)) as runtime:
            assert runtime.head_id == expected_head
            assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not store.db.execute("PRAGMA foreign_key_check").fetchall()
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
            records = [runtime.match_detail(mid) for mid in ids]
            assert [m.match_id for m in records] == list(ids)
            assert all(m.result.rally_log.events and m.result.timeline_log and m.result.stamina_log for m in records)
            print(json.dumps({
                m.match_id: {
                    "record_hash": sha256(m.model_dump_json().encode()).hexdigest(),
                    "slot_checkpoint": m.source_checkpoint_fingerprint,
                }
                for m in records
            }, sort_keys=True))


if __name__ == "__main__":
    _audit_records(*sys.argv[1:])
