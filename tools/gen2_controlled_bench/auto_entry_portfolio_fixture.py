"""Generated sporting geometry and proof controls for a native automatic Entry portfolio."""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, replace

from beta_engine.experiment_gen2.native_auto_entry import (
    AutoQMainSpec,
    reviewed_package,
)

SCHEMA = "native_entry_portfolio_slot.v1"


@dataclass(frozen=True)
class EditionCase:
    edition_id: str
    main_entrants: int
    play_week: int
    seed: int
    first_slot: int = 1
    main_open: int | None = None
    draw_week: int | None = None
    season_index: int = 0

    @property
    def q_finals(self):
        return self.first_slot + (1 if self.main_entrants == 4 else 0)

    @property
    def slots(self):
        return tuple(range(self.first_slot, self.first_slot + 4))

    @property
    def qualifiers(self):
        return 1 if self.main_entrants == 4 else 2

    @property
    def rounds(self):
        return (2, 1, 2, 1) if self.main_entrants == 4 else (2, 4, 2, 1)

    @property
    def field_size(self):
        return self.main_entrants + 4 - self.qualifiers

    def product_spec(self, clock):
        """Use the existing synthetic Entry profile, not a second package system."""
        payload = reviewed_package(clock, main_entrants=self.main_entrants).model_dump(mode="json")["entities"][0]["payload"]
        for field, week in (("week", self.play_week), ("draw_week", self.draw_week or self.play_week - 1)):
            payload[field]["week"] = week
        payload["entry_timing"]["main_open"]["week"] = self.main_open or self.play_week - 4
        for point in (payload["week"], payload["draw_week"], payload["announcement_week"],
                      payload["entry_timing"]["main_open"]):
            point["season_index"] = self.season_index
        for field in ("qualification_slots", "main_slots"):
            payload[field] = [slot + self.first_slot - 1 for slot in payload[field]]
        payload.update(edition_id=self.edition_id, name=f"Generated {self.edition_id}", seed=self.seed)
        return AutoQMainSpec.model_validate_json(json.dumps(payload))


def cases_for(population):
    """Staged controlled density; do not make a larger grid a default test."""
    targets = {
        256: ((7, 8), (7, 4)),
        512: ((7, 8), (7, 4), (12, 4), (12, 8)),
        1000: ((7, 8), (7, 4), (12, 4), (12, 8), (17, 8), (17, 4)),
    }
    try:
        workload = targets[population]
    except KeyError as exc:
        raise ValueError("Generated staged population must be 256, 512 or 1,000") from exc
    return tuple(EditionCase(f"synthetic-scale-entry-{index:02d}", main, week, seed=891 + index)
                 for index, (week, main) in enumerate(workload, start=1))


def stagger_simulation_slots(cases):
    """Same-week play and overlapping Entry windows; independent audited playing slots."""
    return tuple(replace(case, play_week=case.play_week + 2, first_slot=1 + (index % 2) * 4,
                         main_open=case.play_week - 4 + index % 2,
                         draw_week=case.play_week + index % 2)
                 for index, case in enumerate(cases))


def signed_outcomes(cases, editions, counted, *, retired=frozenset()):
    """Validate actual result rows, winning qualifiers and shared-slot player disjointness."""
    by_slot = {}
    actual_count = Counter()
    seen = set()
    outcomes = {}
    awards = {}
    for case in cases:
        edition = editions[case.edition_id]
        rows = edition["matches"]
        rounds = Counter(row["slot"] for row in rows)
        assert tuple(rounds[n] for n in case.slots) == case.rounds
        assert set(rounds) == set(case.slots)
        q_winners = {row["winner_player_id"] for row in rows if row["slot"] == case.q_finals}
        main_open = {row[key] for row in rows if row["slot"] == case.q_finals + 1
                     for key in ("player_a_id", "player_b_id")}
        assert len(q_winners) == case.qualifiers and q_winners <= main_open
        assert len(main_open) == case.main_entrants
        for row in rows:
            slot = (case.play_week, row["slot"])
            actual_count[slot] += 1
            in_slot = by_slot.setdefault(slot, set())
            players = {row["player_a_id"], row["player_b_id"]}
            assert len(players) == 2 and not (players & in_slot)
            assert row["match_id"] not in seen and row["rally_count"] > 0
            seen.add(row["match_id"])
            in_slot.update(players)
        award_rows = edition["results"]
        assert len(award_rows) == case.field_size
        assert len({r["player_id"] for r in award_rows}) == len(award_rows)
        assert all(r["qualification_points"] > 0 for r in award_rows if r["player_id"] in q_winners)
        for row in award_rows:
            awards[(row["player_id"], case.edition_id)] = (row["qualification_points"], row["main_points"])
        outcomes[case.edition_id] = {"matches": len(rows), "qualifiers": len(q_winners),
                                    "rallies": sum(row["rally_count"] for row in rows), "awards": len(award_rows)}
    assert set(editions) == outcomes.keys()
    active_awards = {key: value for key, value in awards.items() if key[0] not in retired}
    assert counted == active_awards
    assert {week for week, slot in actual_count if slot == 1} == {case.play_week for case in cases}
    return {
        "editions": outcomes,
        "global_slots": sorted([week, slot, count] for (week, slot), count in actual_count.items()),
        "exact_signed_outcomes_sha256": hashlib.sha256(
            json.dumps(editions, sort_keys=True, separators=(",", ":")).encode(),
        ).hexdigest(),
    }
