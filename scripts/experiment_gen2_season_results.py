"""EXPERIMENT — DO NOT MERGE. Inspect one Saved season on a read-only connection."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from beta_engine.experiment_gen2.l5store import L5Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path)
    parser.add_argument("--season", type=int, required=True, help="1 = first Run season, 2 = second, ...")
    parser.add_argument("--run-id", default="run")
    parser.add_argument("--branch", default="branch", help="Saved pointer, including a restored fork")
    parser.add_argument("--json", action="store_true", help="Print complete evidence, including match and result IDs")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reconstruct", action="store_true",
                      help="Explicit analysis of an unarchived, previously Saved season")
    mode.add_argument("--publication-week", type=int,
                      help="Show a Saved opening ranking and confirmed results through the prior week")
    args = parser.parse_args()
    if args.season < 1:
        parser.error("--season starts at 1")
    weekly = args.publication_week is not None
    if args.reconstruct or weekly:
        for name in ("G2_INCR", "G2_L5", "G2_K27", "G2_SHARE"):
            os.environ.setdefault(name, "1")
        if weekly:
            from functools import partial

            from beta_engine.experiment_gen2.season_projection import read_published_results

            inspect_season = partial(read_published_results, publication_week=args.publication_week)
        else:
            from beta_engine.experiment_gen2.season_projection import reconstruct_season_results as inspect_season
    else:
        from beta_engine.experiment_gen2.season_results import read_season_results as inspect_season
    from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource

    store = L5Store(args.store, run_id=args.run_id, read_only=True)
    try:
        rid, root = store.branch_head(args.run_id, args.branch)
        header = store.read_header(args.run_id, rid, root)
        pin = SavedRankingSource(args.run_id, args.branch, header["sporting_branch_id"], rid, root)
        result = inspect_season(store, pin, args.season - 1)
    finally:
        store.close()
    if args.json:
        print(json.dumps(result, sort_keys=True, ensure_ascii=False))
        return
    if weekly:
        print(f"Oficiální pořadí při otevření W{args.publication_week}. Výsledky pouze do předchozího týdne.")
    elif "reconstruction" in result:
        print("Dopočítaný přehled z uložené historie. Při uzávěrce chyběl samostatný archiv.")
    scope = result["coverage"]
    print(f"Sezona {args.season} · {args.branch} · {rid}")
    print(f"Potvrzené turnaje Tour od W{scope['first_tour_week']} do W{scope['last_tour_week']}. "
          "Úvodní zápasy před Tour jsou mimo přehled.")
    if scope["missing_start"]:
        print("Začátek sezony není pokrytý.")
    when = f"ve W{args.publication_week}" if weekly else "při uzávěrce"
    print(f"Světová jednička {when} · {result['number_one'] or 'neurčena'}")
    print(f"Turnaje {len(result['tournaments'])} · Zápasy {result['matches']} · Výměny {result['rallies']}")
    print(f"Přidělené body v sezoně · {result['points_awarded']}")
    print(f"Body započtené {when} · {result['points_counted']} (Best {result['policy']['best_n']})")
    for event in result["tournaments"]:
        print(f"W{event['week']:02}  {event['edition_id']}  {event['name']}  ·  {event['winner'] or 'bez vítěze'}")
    print("Tituly podle země původu")
    for code, count in sorted(result["titles_by_origin"].items(), key=lambda p: (-p[1], p[0])):
        print(f"{code}  {count}")
    if scope["unknown_origin_players"]:
        print(f"Hráči bez známé země původu · {scope['unknown_origin_players']}")
    print(f"Otisk přehledu · {result['fingerprint']}")


if __name__ == "__main__":
    main()
