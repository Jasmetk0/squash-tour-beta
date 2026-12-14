"""Audit public FAX receipts without reading a SQLite file or executing sporting code.

The native check can compare two pinned archives from separate producers.
The season check requires the final audit archive and its independently
provided SHA-256. These structural checks complement the L5 replay.
"""

from argparse import ArgumentParser
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZipFile

LABEL = "squash-tour-beta/fax-finals/v5/phase5-20261214/a"
STAGES = ("create", "restart", "history", "check", "validate", "draw", "native", "joint", "play", "verify")
PLAN = "8e34ba0142a04cae97f702fab5d3da8dd0ffa1cbd092094bba153672678fbb51"


def identity(kind, stage, index):
    return kind + "-" + uuid5(NAMESPACE_URL, f"{LABEL}/{stage}/{kind}/{index}").hex


def hex64(value):
    return re.fullmatch("[0-9a-f]{64}", value) is not None


def source(archive, digest):
    with Path(archive).open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != digest:
            raise ValueError(f"Unverified archive {archive}")
        file.seek(0)
        with ZipFile(file) as package:
            contents = {}
            for entry in package.infolist():
                if not re.fullmatch("[a-z0-9-]+[.]json", entry.filename) or entry.file_size > 5_000_000:
                    raise ValueError("Unexpected file in proof archive")
                key = entry.filename[:-5]
                if key in contents:
                    raise ValueError("Duplicate receipt")
                contents[key] = json.loads(package.read(entry))
    return contents


def native(contents, commit, *, tree=None):
    spec = contents["inputs"]
    assert spec["spec"] == "phase5-fax-full.v1" and spec["sha"] == commit
    assert spec["label"] == LABEL and tuple(spec["stages"]) == STAGES
    assert (spec["gen2_seed"], spec["population_seed"], spec["size"]) == (231, 200001, 1000)
    assert (spec["mode"], spec["package"]) == ("native_v87.v1", "official_fax_world")
    assert spec["run"] == identity("run", "create", 0)
    assert spec["branch"] == identity("branch", "create", 0)
    if tree:
        for path, digest in spec["source_files"].items():
            file = (tree / path).resolve()
            assert file.is_relative_to(tree.resolve()) and file.is_file()
            assert hashlib.sha256(file.read_bytes()).hexdigest() == digest, path
    prior, known = [], set()
    for stage in STAGES:
        checkpoint = contents[stage]
        assert checkpoint["stage"] == stage and checkpoint["success"]
        counts = Counter()
        for item in checkpoint["issued"]:
            kind = item["kind"]
            assert item["index"] == counts[kind]
            assert item["id"] == identity(kind, stage, counts[kind])
            assert item["id"] not in known
            known.add(item["id"])
            counts[kind] += 1
        rows = checkpoint["revisions"]
        assert rows and rows[:len(prior)] == prior and len({r["id"] for r in rows}) == len(rows)
        for row in rows:
            assert row["run"] == spec["run"] and row["branch"] == spec["branch"]
            assert row["id"] in known and hex64(row["payload_sha256"])
        prior = rows
    result = contents["verify"]["receipts"]["new_checked"]
    assert result["calendar"] == PLAN and result["week"] == 2 and result["planned_finals"]
    assert result["head"] == prior[-1]["id"] and result["awards"] == 88
    assert sorted(result["confirmed_matches"].values()) == [35, 51]
    assert result["opening_race_results"] == 0 and not result["season_completed"]
    print("FAX5_NATIVE_AUDIT", commit, spec["run"], spec["branch"], len(prior), result["head"],
          result["tour"], result["official_w2"])


def compare(c1, c2):
    issue, raw, receipt, ids = [], [], [], []
    for stage in STAGES:
        left, right = c1[stage], c2[stage]
        if left["issued"] != right["issued"]:
            issue.append(stage)
        if [r["id"] for r in left["revisions"]] != [r["id"] for r in right["revisions"]]:
            ids.append(stage)
        if left["revisions"] != right["revisions"]:
            raw.append(stage)
        if left["receipts"] != right["receipts"]:
            receipt.append(stage)
    print("FAX5_NATIVE_DIFF", dict(issued=issue, saved_ids=ids, stored_payload=raw, receipts=receipt))
    if "migration" in c1 and "migration" in c2:
        first, second = c1["migration"], c2["migration"]
        print("FAX5_NATIVE_STORAGE", first["source_bytes"], second["source_bytes"])
        print("FAX5_NATIVE_MIGRATED", first["migration_root"], second["migration_root"])
        assert first["migration_head"] == second["migration_head"]
        assert first["migration_root"] == second["migration_root"]
    assert not (issue or raw or receipt or ids)


def compact_index(contents):
    """Retain the public recipe and checked revisions after archive expiry."""
    spec = contents["inputs"]
    assert spec["world_tree"] == "01ea1619cd705318d4294d37b50bb655070e0a1b4c18eeecb3807dee40c2cbc1"
    assert all(re.fullmatch(r"[a-zA-Z0-9._/-]+", path) and not path.startswith("/")
               and ".." not in path.split("/") and hex64(value) for path, value in spec["source_files"].items())
    assert re.fullmatch("[0-9a-f]{40}", spec["sha"])
    assert (spec["python"], spec["hashseed"], spec["workers"]) == ("3.11.16", "0", "0")
    native_stages = {}
    for stage in STAGES:
        issued = contents[stage]["issued"]
        assert all(re.fullmatch("[a-z0-9-]{1,60}", row["kind"]) for row in issued)
        native_stages[stage] = [row["id"] for row in issued]
    final = contents["seal"]
    through = final["through"]
    assert final["open"]["season_index"] * 61 + final["open"]["week"] - 1 == through
    ledger = final["history"]
    sequence = [contents["verify"]["receipts"]["new_checked"]["head"]]
    assert ledger[0]["root"] == contents["migration"]["migration_root"] and not ledger[0]["commands"]
    for week in range(2, min(through, 60) + 1):
        record = contents[f"week-{week:02}"]
        ids = record["revision_ids"]
        assert record["week"] == week
        assert ids and ids == [identity("gen2-saved", f"after-migration-week-{week}", i) for i in range(len(ids))]
        sequence.extend(ids)
        assert ledger[len(sequence)-1]["root"] == record["new_state"]["root"]
        assert record["new_state"]["head"] == ids[-1]
    closing = [identity("gen2-saved", "after-migration-week-61", i) for i in range(5)]
    closing.append(identity("gen2-saved", "after-migration-week-62", 0))
    remaining = len(ledger) - len(sequence)
    assert 0 <= remaining <= 6 and (through >= 60 or remaining == 0)
    sequence.extend(closing[:remaining])
    assert sequence == [r["id"] for r in ledger] and len(sequence) == len(set(sequence))
    assert all(hex64(r["root"]) and all(hex64(c) for c in r["commands"]) for r in ledger)
    assert (ledger[-1]["root"], sequence[-1]) == (final["state"]["root"], final["state"]["head"])
    steps = [c for r in ledger for c in r["commands"]]
    assert len(steps) == final["commands"]
    fields = ("spec", "sha", "label", "run", "branch", "gen2_seed", "population_seed", "size",
              "mode", "package", "world_tree", "python", "hashseed", "workers", "source_files")
    assert spec["schedule"] == dict(main=[2, 4, 6], qualification=[], policy="native_canonical_round_schedule.v2")
    return {
        "spec": "phase5-fax-identities.v1",
        "inputs": {**{field: spec[field] for field in fields}, "schedule": spec["schedule"]},
        "stages": list(STAGES),
        "issued_native_ids": native_stages,
        "native_revisions": [[r["id"], r["payload_sha256"]] for r in contents["verify"]["revisions"]],
        "through": through,
        "command_count": len(steps),
        "command_digests_joined_sha256": hashlib.sha256("".join(steps).encode("ascii")).hexdigest(),
        "ledger_columns": ["id", "root", "command_count"],
        "ledger": [[r["id"], r["root"], len(r["commands"])] for r in ledger],
    }


def emit_index(contents):
    index = compact_index(contents)
    print("FAX5_IDENTITY_PROOF", index["through"], len(index["ledger"]), index["command_count"],
          index["ledger"][-1][0], index["ledger"][-1][1])
    ledger = index.pop("ledger")
    print("IDENTITY_HEADER", json.dumps(index, sort_keys=True, separators=(",", ":")))
    for start in range(0, len(ledger), 20):
        print("IDENTITY_ROWS", json.dumps(ledger[start:start+20], separators=(",", ":")))


def annual_receipts(contents):
    week = contents["week-60"]
    confirmed = week["confirmed"]
    assert sorted(confirmed) == [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 80)]
    assert all(len(row) == 3 and hex64(row[2]) for row in confirmed.values())
    for index, event in enumerate(sorted(confirmed), 1):
        assert tuple(confirmed[event][:2]) == ((35, 36) if index % 2 else (51, 52))
    assert sum(row[0] for row in confirmed.values()) == 3389
    assert sum(row[1] for row in confirmed.values()) == 3468
    assert sum(row[1] for k, row in confirmed.items() if not k.endswith("079")) == 3432
    assert hex64(week["host_notice"]) and type(week["opportunities"]) is int
    available = dict(confirmed=79, regular_matches=3389, regular_awards=3468,
                     host_notice=week["host_notice"], opportunities=week["opportunities"])
    for stage in ("select", "adopt", "play", "transition", "continue", "reopen"):
        if "finals-" + stage not in contents:
            break
        row = dict(contents["finals-" + stage])
        ids = row.pop("saved", [])
        assert all(re.fullmatch("gen2-saved-[0-9a-f]{32}", value) for value in ids)
        assert all(re.fullmatch("[a-z_]+", key) for key in row)
        if stage == "adopt":
            saved_source = row.pop("saved_source")
            assert saved_source == contents["finals-select"]["saved"][-1]
        for key, value in row.items():
            assert (type(value) is int or value == [2, 4, 6]
                    or value in ("week_transition_completed", "season_transition_completed")
                    or isinstance(value, str) and hex64(value)), (stage, key, type(value).__name__)
        available[stage] = row
    if "select" in available:
        selection = available["select"]
        assert selection["best_n"] == 15 and selection["eligible_awards"] == 3432
        assert 1 <= selection["direct"] <= 2 and selection["direct"] + selection["from_race"] == 8
    if "play" in available:
        played = available["play"]
        assert played["confirmed"] == 80 and played["matches"] == 7
        assert played["awards"] == 8 and played["points"] == 5600 and played["slots"] == [2, 4, 6]
    if "reopen" in available:
        assert available["transition"]["official"] == available["reopen"]["official"]
        assert available["continue"]["publication"] == available["reopen"]["publication"]
        assert available["reopen"]["season"] == 2 and available["reopen"]["week"] == 2
    print("ANNUAL_RECEIPTS", json.dumps(available, sort_keys=True, separators=(",", ":")))


def season(contents):
    saved = contents["seal"]
    history = saved["history"]
    assert saved["through"] == 62 and (saved["open"]["season_index"], saved["open"]["week"]) == (1, 2)
    assert history[0] == dict(id=contents["verify"]["receipts"]["new_checked"]["head"],
                              root=contents["migration"]["migration_root"], commands=[])
    sequence = [history[0]["id"]]
    total_matches = 86
    for week in range(2, 61):
        record = contents[f"week-{week:02}"]
        assert record["week"] == week
        ids = record["revision_ids"]
        expected = [identity("gen2-saved", f"after-migration-week-{week}", i) for i in range(len(ids))]
        assert ids == expected and ids
        sequence.extend(ids)
        assert ids[-1] == history[len(sequence)-1]["id"] == record["new_state"]["head"]
        assert record["new_state"]["root"] == history[len(sequence)-1]["root"]
        total_matches += record["matches"]
    assert total_matches == 3389 and len(contents["week-60"]["confirmed"]) == 79
    for name in ("select", "adopt", "play", "transition", "continue"):
        record = contents["finals-" + name]
        assert len(record["saved"]) == (2 if name == "play" else 1)
        sequence.extend(record["saved"])
        assert contents["after-" + name]["history"] == history[:len(sequence)]
    assert sequence[-6:] == [identity("gen2-saved", "after-migration-week-61", i) for i in range(5)] + [
        identity("gen2-saved", "after-migration-week-62", 0),
    ]
    assert len(sequence) == len(set(sequence)) and sequence == [r["id"] for r in history]
    assert all(hex64(r["root"]) and all(hex64(s) for s in r["commands"]) for r in history)
    assert history[-1]["root"] == saved["state"]["root"] == contents["replay"]["root"]
    assert history[-1]["id"] == saved["state"]["head"]
    assert sum(len(row["commands"]) for row in history) == saved["commands"]
    checked = contents["replay"]["checked"]
    assert checked == dict(revisions=len(history)-1, steps=saved["commands"], started_at=sequence[0],
                           head=sequence[-1], anchor="not-used")
    field, played = contents["finals-select"], contents["finals-play"]
    assert field["eligible_awards"] == 3432 and field["best_n"] == 15
    assert 1 <= field["direct"] <= 2 and field["direct"] + field["from_race"] == 8
    assert field["withdrawals"] == 0 and played["confirmed"] == 80 and played["matches"] == 7
    assert played["awards"] == 8 and played["points"] == 5600 and played["slots"] == [2, 4, 6]
    assert contents["finals-transition"]["official"] == contents["finals-reopen"]["official"]
    assert contents["finals-reopen"]["season"] == 2 and contents["finals-reopen"]["week"] == 2
    print("FAX5_SEASON_AUDIT", total_matches + 7, saved["commands"], len(sequence)-1, sequence[-1],
          saved["state"]["root"], contents["replay"]["size"], contents["replay"]["database"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The verifier requires enabled assertions")
    cli = ArgumentParser()
    cli.add_argument("archive")
    cli.add_argument("digest")
    cli.add_argument("commit")
    cli.add_argument("--compare", nargs=3, metavar=("ZIP", "SHA256", "COMMIT"))
    cli.add_argument("--tree", type=Path)
    cli.add_argument("--season", action="store_true")
    cli.add_argument("--emit-index", action="store_true")
    cli.add_argument("--expect-index", type=Path)
    args = cli.parse_args()
    current = source(args.archive, args.digest)
    native(current, args.commit, tree=args.tree)
    if args.emit_index:
        emit_index(current)
        if current["seal"]["through"] >= 60:
            annual_receipts(current)
    if args.expect_index:
        assert json.loads(args.expect_index.read_text()) == compact_index(current)
    if args.compare:
        path, digest, commit = args.compare
        other = source(path, digest)
        native(other, commit)
        compare(current, other)
    if args.season:
        season(current)
