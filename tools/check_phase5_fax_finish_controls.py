"""Receipt integrity checks without a simulator or player files."""

from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

from check_phase5_fax_finish import check_awards, validate_chain


def reject(fn):
    try:
        fn()
    except AssertionError:
        return
    raise AssertionError("Expected altered evidence to be rejected")


def test_chain(index, rows):
    def validate(items):
        lookup = {row["id"]: row["commands"] for row in items}
        chain = [(row["id"], row["root"]) for row in items]
        validate_chain(index, chain, lambda rid, root: lookup[rid])

    validate(rows)
    changed = deepcopy(rows)
    changed[-1]["commands"][0] = "0"*64
    reject(lambda: validate(changed))
    changed = deepcopy(rows)
    changed[-1]["root"] = "0"*64
    reject(lambda: validate(changed))


def test_awards():
    # Input-shape checks only. These eight integer labels do not identify Run players.
    awards = [{"player_id": i, "ranking_points_awarded": points}
              for i, points in enumerate((1800, 1100, 650, 650, 350, 350, 350, 350))]
    terminal = dict(prepared_awards=awards, winner_player_id=0)
    contributions = [SimpleNamespace(
        player_id=row["player_id"], points=row["ranking_points_awarded"],
        first_publication_week=SimpleNamespace(season_index=1, week=1),
    ) for row in awards]
    check_awards(terminal, 0, tuple(range(8)), contributions)
    reject(lambda: check_awards(terminal, 1, tuple(range(8)), contributions))
    reject(lambda: check_awards(dict(terminal, winner_player_id=1), 1, tuple(range(8)), contributions))
    reject(lambda: check_awards(terminal, 0, tuple(range(1, 9)), contributions))
    contributions[0].first_publication_week.week = 2
    reject(lambda: check_awards(terminal, 0, tuple(range(8)), contributions))
    contributions[0].first_publication_week.week = 1
    contributions[0].points = 1100
    reject(lambda: check_awards(terminal, 0, tuple(range(8)), contributions))


if __name__ == "__main__":
    with ZipFile(sys.argv[1]) as archive:
        actual = json.loads(archive.read("seal.json"))["history"]
    test_chain(json.loads(Path(sys.argv[2]).read_text()), actual)
    test_awards()
    print("FAX5_LOCAL_CHECKS", "actual ledger structure passed, winner verifier helper checks passed")
