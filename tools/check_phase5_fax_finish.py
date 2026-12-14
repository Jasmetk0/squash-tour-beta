"""Check the champion against an existing, privately held S2 W2 copy. Never simulate a match."""

from argparse import ArgumentParser
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


def validate_chain(index, chain, steps_for):
    assert index["spec"] == "phase5-fax-identities.v1" and index["through"] == 62
    assert len(chain) == len(index["ledger"]) == 337
    digests = []
    for (rid, root), (expected_id, expected_root, n) in zip(chain, index["ledger"], strict=True):
        assert (rid, root) == (expected_id, expected_root)
        steps = steps_for(rid, root)
        assert len(steps) == n
        digests.extend(steps)
    assert len(digests) == index["command_count"] == 730
    actual = hashlib.sha256("".join(digests).encode("ascii")).hexdigest()
    assert actual == index["command_digests_joined_sha256"]


def check_awards(terminal, winner_id, field, contributions):
    awards = {r["player_id"]: r["ranking_points_awarded"] for r in terminal["prepared_awards"]}
    published = {r.player_id: r.points for r in contributions}
    assert sorted(awards.values()) == [350, 350, 350, 350, 650, 650, 1100, 1800]
    assert len(terminal["prepared_awards"]) == len(contributions) == len(field) == 8
    assert set(awards) == set(field)
    assert terminal["winner_player_id"] == winner_id and awards[winner_id] == 1800
    assert published == awards
    assert all((r.first_publication_week.season_index, r.first_publication_week.week) == (1, 1)
               for r in contributions)


def verify_result(rt, evidence):
    from beta_engine.application.fax_opening_history import CALENDAR
    from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID, FINALS_KEY, FaxReferenceFinalsPlan
    from beta_engine.domain.finals import (
        WorldTourFinalsParticipantSelectionConfiguration,
        WorldTourFinalsParticipantSelectionSnapshot,
        WorldTourFinalsRaceSnapshot,
        select_world_tour_finals_participants,
    )
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.fax_finals_draw import parse
    from beta_engine.experiment_gen2.fax_finals_entry import COMMAND
    from beta_engine.experiment_gen2.fax_finals_race import completions, winner
    from beta_engine.experiment_gen2.fax_regular_sources import sources

    assert rt.cp.week.ordinal == 62 and not rt.pending and rt.signed == rt.state
    packages, _, _ = sources(rt)
    calendar, = [v for v in packages.package_versions if v.package_id == CALENDAR]
    plan = FaxReferenceFinalsPlan.model_validate(calendar.provenance[FINALS_KEY])
    played = completions(rt)
    assert len(played) == 80 and FINALS_ID in played
    recorded = rt.history_receipt(COMMAND)
    component = recorded.result["entry"]["component"]
    assert canonical_hash(component) == evidence["select"]["component"]
    source = parse(rt, component, plan)

    def decode(name, model):
        row, = component[name]
        return model.model_validate_json(row["payload_json"])

    selected = decode("finals_participant_snapshots", WorldTourFinalsParticipantSelectionSnapshot)
    config = decode("finals_participant_configurations", WorldTourFinalsParticipantSelectionConfiguration)
    race = decode("finals_race_snapshots", WorldTourFinalsRaceSnapshot)
    assert selected.fingerprint == evidence["select"]["participants"]
    assert race.fingerprint == evidence["select"]["race"]
    direct = tuple(winner(rt, eid, played[eid]) for eid in plan.direct_entry_event_ids)
    assert len({pid for _, pid in direct}) == evidence["select"]["direct"]
    assert selected == select_world_tour_finals_participants(
        configuration=config, race_snapshot=race, direct_entry_winners=direct,
    )
    entrants = tuple(p.player_id for p in selected.participants)
    assert source.draw_input.direct_main_player_ids == entrants
    assert source.draw_input.main_seed_player_ids == entrants[:2]
    assert not component.get("finals_replacement_authorities") and not source.draw_input.withdrawn_player_ids
    tournament = rt.history_edition(FINALS_ID)
    assert tournament.result_confirmed and tournament.draw == source.draw
    terminal = played[FINALS_ID]
    assert tournament.tournament_fingerprint == terminal["fingerprint"] == evidence["play"]["terminal"]
    assert canonical_hash(sorted(terminal["match_ids"])) == evidence["play"]["match_ids"]
    assert len(set(terminal["match_ids"])) == len(terminal["match_ids"]) == 7
    _, champion = winner(rt, FINALS_ID, terminal)
    contributions = [r for r in rt.ranking_results(rt.state, rt.cp, rt.cp.week, rt.clock)
                     if r.edition_id == FINALS_ID]
    check_awards(terminal, champion, entrants, contributions)
    assert canonical_hash([r.model_dump(mode="json") for r in contributions]) == evidence["reopen"]["publication"]
    return champion


def read_copy(database, index, evidence):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import lineage
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    run, branch = index["inputs"]["run"], index["inputs"]["branch"]
    with closing(L5Store(database, run_id=run)) as store:
        validate_chain(index, lineage(store, run, branch), lambda rid, root: store.read_header(run, rid, root)["steps"])
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            return verify_result(rt, evidence)


def main():
    if not __debug__:
        raise RuntimeError("The verifier requires enabled assertions")
    cli = ArgumentParser()
    cli.add_argument("database", type=Path)
    cli.add_argument("--evidence", type=Path, default=Path("docs/diagnostics/gen2_phase5"))
    cli.add_argument("--show-player-id", action="store_true", help="Display the synthetic ID only on a private terminal")
    args = cli.parse_args()
    index = json.loads((args.evidence / "fax_finals_identities.json").read_text())
    evidence = json.loads((args.evidence / "fax_finals_runs.json").read_text())["annual"]["season_summary"]
    source_uri = args.database.resolve(strict=True).as_uri() + "?mode=ro"
    with TemporaryDirectory() as directory:
        copy = Path(directory) / "copy.db"
        with closing(sqlite3.connect(source_uri, uri=True)) as src, closing(sqlite3.connect(copy)) as dst:
            src.backup(dst)
            assert dst.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        champion = read_copy(copy, index, evidence)
    print("Finals champion matches the unique terminal and the 1800-point contribution.")
    if args.show_player_id:
        print(champion)


if __name__ == "__main__":
    main()
