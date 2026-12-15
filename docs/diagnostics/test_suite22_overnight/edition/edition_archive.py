"""Check the archived measurements with stdlib only. No API, database or git access."""

import json
from hashlib import blake2b, sha256
from pathlib import Path

from edition_checks import PLAN, PLAY, _unique, digest, encoded, equal

HERE = Path(__file__).resolve().parent
LABELS = ("stock", "ledger", "control")
FAULTS = [
    "source_head",
    "preview_digest",
    "confirmation_integer",
    "save_version_boolean",
    "save_parent",
    "same_count_route",
    "readback_sporting",
    "readback_revision",
    "ranking",
    "checkpoint",
]


def reconstructed(profiles, cp, expected):
    """Recompute the 456 decisions given a profile and the measured source hash."""
    attrs = profiles["attributes"]
    roster = profiles["players"]
    assert len(roster) == 8 and len(set(attrs)) == len(attrs) == 57
    result, rolls = {}, {}
    for pid, (threshold, original, directions) in sorted(roster.items()):
        assert type(threshold) is int and 0 <= threshold < 60000
        result[pid] = {}
        for key, base, direction in zip(attrs, original, directions, strict=True):
            assert type(base) is int and 0 <= base <= 200
            assert type(direction) is int and direction in (-1, 0, 1)
            row = f"calendar-annual-development.provisional.v1|{cp}|231|{pid}|{key}"
            h = blake2b(row.encode(), digest_size=8)
            roll = int(h.hexdigest(), 16) % 60000
            target = base + direction if roll < threshold else base
            target = min(200, max(0, target))
            rolls[pid, key] = [base, target, direction, threshold, roll]
            result[pid][key] = target
    equal(digest(result), expected)
    return rolls


def compare(a, b):
    equal(sorted(a), sorted(b))
    return [
        [pid, key, a[pid, key], b[pid, key]]
        for pid, key in sorted(a)
        if a[pid, key][1] != b[pid, key][1]
    ]


def check_arm(label, record, report, fields):
    arm = report["arms"][label]
    control = label == "control"
    http = arm["http"]
    negative = record["controls"][label]
    equal(negative["decoded_sha256"], http["play"]["decoded_sha256"])
    equal(negative["rejected"], FAULTS)
    audit = record["receipt_audit"][label]
    equal(audit["algorithm"], "sha256" if label == "stock" else "g2.l5")
    n = 5 if control else 12
    equal(
        [audit["kind"], audit["saves"], audit["rejected_kind_or_digest"]],
        ["calendar_tour_authority", n, 2 * n],
    )
    for stage, commands in (
        [("play", PLAY)] if control else [("plan", PLAN), ("play", PLAY)]
    ):
        trace = http[stage]
        equal(trace["count"], 27 if stage == "play" else 62)
        equal([r["command"] for r in trace["commands"]], commands)
        indices = range(5) if stage == "play" else (0, 1, 2, 3, 4, 5, 5, 5, 6, 6, 6)
        equal(
            [r["source"] for r in trace["commands"]],
            [trace["heads"][i] for i in indices],
        )
        equal(digest(trace["heads"]), record["head_chain_sha256"][label][stage])
        equal(
            audit["command_inputs_sha256"][stage],
            record["receipt_audit"]["stock"]["command_inputs_sha256"][stage],
        )
        assert (
            len(trace["heads"])
            == len(set(trace["heads"]))
            == (6 if stage == "play" else 8)
        )
    if not control:
        equal(http["plan"]["heads"][-1], http["play"]["heads"][0])
        equal(arm["created_heads"], http["plan"]["heads"][:2])
    if label != "stock":
        replay = report["source_and_replay"]["replay"][label]
        equal(
            replay["started_at"],
            arm["first_played_head"]
            if control
            else report["source_and_replay"]["root"],
        )
        equal(
            [replay["anchor"], replay["head"], replay["steps"], replay["revisions"]],
            [
                "not-used",
                http["play"]["heads"][-1],
                5 if control else 23,
                5 if control else 19,
            ],
        )
    equal(arm["first_played_head"], http["play"]["heads"][0])
    equal(arm["persisted_completed"], [0])
    equal(arm["start_reported_completed"], [0] if label == "stock" else [])
    views = PLAY if control else PLAN[:5] + [PLAN[7], PLAN[10]] + PLAY
    equal(
        arm["reported_completed"],
        {x: [0] if label == "stock" or x in PLAN[:2] else [] for x in views},
    )
    equal(arm["checked_attributes"], 456)
    equal([row[2] for row in arm["rank_points"]], [200, 200, 120, 120, 60, 60, 60, 60])
    equal(arm["rank_points"], report["arms"]["stock"]["rank_points"])
    return reconstructed(
        fields["profiles"],
        arm["checkpoint_before_each_slot_and_week"][-1],
        fields["target_attribute_maps_sha256"][label],
    )


def parse(data):
    obj = json.loads(data, object_pairs_hook=_unique)
    encoded(obj)  # Reject any non-finite JSON numbers.
    return obj


def check(name, record, directory=HERE):
    raw = (directory / f"{name}.json").read_bytes()
    equal(sha256(raw).hexdigest(), record["report_sha256"])
    report = parse(raw)
    fields_raw = (directory / f"{name}-fields.json").read_bytes()
    equal(sha256(fields_raw).hexdigest(), record["fields_sha256"])
    fields = parse(fields_raw)
    equal(record["capture"]["source"], "72c4602a4be85dae75602747ee0a2aecc2955d00")
    equal(record["capture"]["checkout"], "365ce9c6e6e77dc0132b4bc7eca26870fd049488")
    for filename, checksum in record["capture"]["scripts"].items():
        equal(sha256((HERE / filename).read_bytes()).hexdigest(), checksum)
    if name != "fresh":
        equal(record["capture"]["external_source_unchanged"], True)
    terms = record["terminal_outcomes"]
    equal(
        [
            terms[k + "_exit"]
            for k in (
                "probe",
                "controls",
                "history",
                "live_wrapper",
                "receipts",
                "fields",
            )
        ],
        [0, 0, 1, 0, 0, 0],
    )
    equal(report["mismatch"], True)
    equal(terms["terminal_marker"], f"EDITION_PARITY {digest(report)} mismatch True")
    equal(record["migration"]["exit"], 0)
    equal(record["migration"]["head"], report["arms"]["stock"]["first_played_head"])
    equal(sorted(report["arms"]), sorted(LABELS))
    rolls = {k: check_arm(k, record, report, fields) for k in LABELS}
    stock = report["arms"]["stock"]
    for key in ("control", "ledger"):
        other = report["arms"][key]
        delta = compare(rolls["stock"], rolls[key])
        equal(report["versus_stock"][key]["development_differences"], delta)
        equal(stock["completed_players"], other["completed_players"])
        equal(
            stock["checkpoint_before_each_slot_and_week"][0],
            other["checkpoint_before_each_slot_and_week"][0],
        )
        equal(sorted(stock["matches"]), sorted(other["matches"]))
        assert len(stock["matches"]) == 6
        for mid, m in stock["matches"].items():
            for field in (
                "score",
                "seed",
                "rally_facts",
                "projected_attributes",
                "input_context",
                "health",
            ):
                equal(m[field], other["matches"][mid][field])
    control = report["arms"]["control"]
    for key in (
        "matches",
        "final_checkpoint",
        "target_players",
        "ranking",
        "created_heads",
        "first_played_head",
    ):
        equal(stock[key], control[key])
    equal(
        fields["changed_leaf_counts_vs_stock"]["control"],
        {"publication": {}, "slots": {}, "transition": {}},
    )
    n = len(compare(rolls["stock"], rolls["ledger"]))
    paths = fields["changed_leaf_counts_vs_stock"]["ledger"]
    equal(
        paths["publication"],
        {"input_fingerprint": 1, "rows[].counted_results[].source_fingerprint": 8},
    )
    expected = {"advance.source_checkpoint_fingerprint": 1}
    if n:
        expected.update(
            {
                f"advance.{stage}_players[].attributes[][]": n
                for stage in ("developed", "recovered", "target")
            }
        )
    equal(paths["transition"], expected)
    assert all(
        path.endswith(("_fingerprint", "_hash", "_head", "command_id"))
        for path in paths["slots"]
    )
    print(name, "development differences", n, "control 0")
    return rolls


def check_restore(terms, name):
    creation = name == "creation"
    raw = (HERE / f"{name}.json").read_bytes()
    equal(sha256(raw).hexdigest(), terms["report_sha256"])
    data = parse(raw)
    equal(data["checkout"], terms["checkout"])
    equal(
        data["script"], sha256((HERE / f"edition_{name}.py").read_bytes()).hexdigest()
    )
    equal(
        terms["terminal_marker"],
        f"EDITION_{name.upper()} {digest(data)} development_mismatch True",
    )
    equal([data["development_mismatch"], terms["exit"]], [True, 1])
    source = parse((HERE / "base.json").read_bytes())
    base = source["arms"]["ledger" if creation else "control"]
    template = base["http"]["play"]
    equal(data["previous"], template["heads"][-1])
    equal(
        data["control_trace"],
        base["http"]["plan" if creation else "play"]["decoded_sha256"],
    )
    profiles = parse((HERE / "base-fields.json").read_bytes())["profiles"]
    values = []
    first, second, last = data["trials"]
    assert first["whole_initial_view"] != second["whole_initial_view"]
    assert first["restore"]["root"] != second["restore"]["root"]
    equal(first["restore"], last["restore"])
    if creation:
        a, b, c = data["pre_schedule_sha256"]
        assert a == c and a != b
        equal(data["changed_before_schedule"], {"authorities[].created_saved_head": 1})
    else:
        equal(first["whole_initial_view"], last["whole_initial_view"])
        equal(data["changed_before_schedule"], {})
    for proof, letter in zip(data["trials"], "aba", strict=True):
        arm = proof["arm"]
        play = arm["http"]["play"]
        identity = "restored-common-play" if creation else f"restored-s2w4-{letter}"
        equal([arm["first_played_head"], play["heads"][0]], [identity] * 2)
        expected = f"creation-{letter}" if creation else identity
        equal(proof["restore"]["revision_id"], expected)
        if creation:
            equal(proof["rejoined"]["revision_id"], identity)
            equal(proof["planned"]["intent"], first["planned"]["intent"])
            equal(len(set(proof["planned"]["heads"])), 7)
            equal(arm["created_heads"], [base["created_heads"][0], expected])
        else:
            equal(arm["created_heads"], base["created_heads"])
        equal(play["count"], 27)
        equal([cmd["source"] for cmd in play["commands"]], play["heads"][:-1])
        equal([cmd["command"] for cmd in play["commands"]], PLAY)
        equal(arm["persisted_completed"], [0])
        equal(arm["start_reported_completed"], [])
        equal(arm["reported_completed"], {k: [] for k in PLAY})
        equal(
            arm["checkpoint_before_each_slot_and_week"][0],
            base["checkpoint_before_each_slot_and_week"][0],
        )
        for field in (
            "completed_players",
            "policy",
            "lifecycle",
            "health",
            "rank_points",
        ):
            equal(arm[field], base[field])
        equal(proof["rejected_missing_ancestor"], True)
        equal(
            proof["negative_control"],
            {"decoded_sha256": play["decoded_sha256"], "rejected": FAULTS},
        )
        audit = proof["receipt_audit"]
        equal(
            [audit["kind"], audit["saves"], audit["rejected_kind_or_digest"]],
            ["calendar_tour_authority", 5, 10],
        )
        equal(
            audit["command_inputs_sha256"],
            first["receipt_audit"]["command_inputs_sha256"],
        )
        equal(
            proof["replay"],
            {
                "steps": 39 if creation else 10,
                "revisions": 33 if creation else 11,
                "started_at": source["source_and_replay"]["root"]
                if creation
                else template["heads"][0],
                "anchor": "not-used",
                "head": play["heads"][-1],
            },
        )
        values.append(
            reconstructed(
                profiles,
                arm["checkpoint_before_each_slot_and_week"][-1],
                proof["target_attribute_maps_sha256"],
            )
        )
    for key in ("matches", "final_checkpoint", "target_players", "ranking"):
        equal(first["arm"][key], last["arm"][key])
    delta = compare(values[0], values[1])
    assert delta
    equal(delta, data["A_B"]["development_differences"])
    equal(compare(values[0], values[2]), [])
    equal(data["A_A"]["development_differences"], [])
    print(name, "A/B", len(delta), "A/A", 0)


def main():
    campaign = parse((HERE / "campaign.json").read_bytes())
    for filename, checksum in campaign["supplements"].items():
        equal(sha256((HERE / filename).read_bytes()).hexdigest(), checksum)
    records = campaign["observations"]
    equal(sorted(records), ["base", "fresh", "repeat"])
    equal(
        records["base"]["capture"]["reference"],
        records["repeat"]["capture"]["reference"],
    )
    equal(records["fresh"]["capture"]["reference"], None)
    rolls = {name: check(name, r) for name, r in records.items()}
    first, second = (
        parse((HERE / f"{name}.json").read_bytes()) for name in ("base", "repeat")
    )
    equal(
        first["source_and_replay"]["boundary"], second["source_and_replay"]["boundary"]
    )
    for k in LABELS:
        a, b = first["arms"][k], second["arms"][k]
        equal(a["created_heads"][0], b["created_heads"][0])
        assert a["created_heads"][1] != b["created_heads"][1]
        assert a["first_played_head"] != b["first_played_head"]
        differences = compare(rolls["base"][k], rolls["repeat"][k])
        equal(
            campaign["same_source"]["comparison"][k]["development_differences"],
            differences,
        )
        print("same runtime repeat", k, len(differences))
    for name in ("restore", "creation"):
        check_restore(campaign[name], name)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    main()
