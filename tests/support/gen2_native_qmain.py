"""Authored neutral Q/Main inputs and reusable real-native creation fixtures."""

import json
import subprocess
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
        assert preview["edition_package"]["edition_id"] == self.edition_id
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
