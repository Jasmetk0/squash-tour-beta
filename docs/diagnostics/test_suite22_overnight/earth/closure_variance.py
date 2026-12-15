"""Explain stock width differences without granting a pass for unequal sporting state.

A signed, full-width trial includes generated revision identities. Keep the
unconditional comparison strict. This separate diagnostic preserves evidence
even when the stock comparison rejects the apparent pairing.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import closure_compare as strict
import growth

from scripts.profile_native_week_ab import digest, require, write


def change_map(player):
    return {change["attribute"]: change for change in player["changes"]}


def previous_equal(left, right):
    keys = ("before_sha256", "before_attributes_sha256", "threshold", "player")
    return all(left[k] == right[k] for k in keys)


def change_witness(event, player, attr):
    # This is the draw that corresponds to the record's identity. The engine
    # can omit a draw entirely when a player is ineligible for that attribute.
    data = {**event, "policy": {"policy_id": event["policy_id"]}}
    candidate = growth.draw(data, player["player"], attr)
    changed = change_map(player).get(attr)
    if changed:
        require(candidate == changed["draw"], "Draw mismatch")
    return {
        "checkpoint": event["source_checkpoint_fingerprint"],
        "saved_head": event["source_saved_head"],
        "modulus": 10000 * event["completed_week"]["calendar"]["weeks_per_year"],
        "candidate_draw": candidate,
        "observed_change": changed,
    }


def player_differences(events, left, right):
    if not previous_equal(left, right):
        return []
    mismatch = change_map(left).keys() ^ change_map(right).keys()
    return [
        {
            "stage": events[0]["command_id"],
            "seed": events[0]["seed"],
            "player": left["player"],
            "attribute": attr,
            "threshold": left["threshold"],
            "before_sha256": left["before_sha256"],
            "first": change_witness(events[0], left, attr),
            "second": change_witness(events[1], right, attr),
        }
        for attr in sorted(mismatch)
    ]


def development(first, second):
    results = []
    fields = ("command_id", "seed", "policy_id", "policy_sha256", "completed_week")
    for a, b in zip(first, second, strict=True):
        require(all(a[k] == b[k] for k in fields), "Development inputs differ")
        for u, v in zip(a["players"], b["players"], strict=True):
            results.extend(player_differences((a, b), u, v))
    return results


def difference(first, second):
    a, b = first["sports"], second["sports"]
    require(a.keys() == b.keys(), "Changed sports schema")
    return {
        "same_sporting_records": a == b,
        "first_sha256": digest(a),
        "second_sha256": digest(b),
        "changed_components": [name for name, value in a.items() if value != b[name]],
        "different_match_results": [
            u["match"]
            for u, v in zip(
                [*a["elimination_matches"], a["exhibition"]],
                [*b["elimination_matches"], b["exhibition"]],
                strict=True,
            )
            if u["linked_result_sha256"] != v["linked_result_sha256"]
        ],
        "development_witnesses": development(
            first["development"], second["development"]
        ),
    }


def strict_check(operation, expected):
    try:
        operation()
    except ValueError as exc:
        require(str(exc) == expected, "Unexpected comparison failure")
        return {"accepted": False, "reason": str(exc)}
    return {"accepted": True}


def comparisons(stock, fixed):
    report = {}
    for width, node in strict.NODES.items():
        a, b = stock["pair"]["states"][node], stock[width]["states"][node]
        c, d = fixed["pair"]["states"][node], fixed[width]["states"][node]
        facts = strict.comparable_facts(a)
        require(
            all(strict.comparable_facts(state) == facts for state in (b, c, d)),
            "Different operation sequence",
        )
        report[width] = {
            "operation_signature": digest(facts),
            "stock_pair_vs_single": difference(a, b),
            "fixed_pair_vs_single": difference(c, d),
            "pair_stock_vs_fixed": difference(a, c),
            "single_stock_vs_fixed": difference(b, d),
        }
    return report


def audit(stock, fixed, pin):
    meta = stock["pair"]["metadata"]
    require(meta["commit"] == pin, "Wrong SHA")
    # The fixed series must match exactly, including Saved identities.
    exact = strict.compare(fixed, meta, True)
    for layout in strict.TARGETS:
        strict.verify_identity(layout, stock[layout], meta, False)
    return {
        "metadata": meta,
        "accepted_performance_saving": False,
        "strict_stock": strict_check(
            lambda: strict.compare(stock, meta, False), "Sporting outcomes differ"
        ),
        "strict_technical_ids": strict_check(
            lambda: strict.compare_technical_ids(stock, fixed),
            "Changing technical IDs affected sporting results",
        ),
        "comparisons": comparisons(stock, fixed),
        "stock_observations": strict.timing(stock),
        "fixed": exact,
        "rejected_memory_only_changes": strict.controls(fixed, meta),
        "input_digests": {
            k: digest(records) for k, records in [("stock", stock), ("fixed", fixed)]
        },
    }


def run(source, output, pin):
    stock, fixed = (strict.read(source, mode) for mode in ("stock", "fixed"))
    report = audit(stock, fixed, pin)
    output.mkdir()
    with (output / "closure-runs.jsonl").open("x", encoding="utf-8") as stream:
        for group in (stock, fixed):
            for row in group.values():
                stream.write(
                    json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n"
                )
    write(output / "closure-variance.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--commit", default="642e209574408af660c8c44713e6e6133812aad9")
    args = parser.parse_args()
    run(args.directory, args.output, args.commit)
