"""Receipt evidence is an additional cross-check of a closed FAX benchmark."""

import copy
import json
from types import SimpleNamespace

import pytest

from tools.gen2_perf_lab import receipts


def _steps():
    saved = []
    replies = {}
    requests = {}
    expected = []
    for i in (1, 2):
        revision = f"rev-{i:06d}"
        key = f"input-{i}"
        root = str(i) * 64
        parent = saved[-1][0] if saved else "genesis"
        header = {"sequence": i + 1, "steps": [key], "kind": "calendar_tour_authority",
                  "parent_revision_id": parent}
        saved.append((revision, root, header))
        command = {"command_id": str(i), "action": "transition", "expected_saved_head": parent}
        requests[key] = {"command": command, "explicit_confirmation": True}
        result = {"verified": i, "events": ["a", "b"]}
        replies[str(i)] = {
            "command_id": str(i),
            "request": copy.deepcopy(requests[key]),
            "result": result,
        }
        expected.append([revision, "transition", root, receipts.canonical_hash(result)])
    store = SimpleNamespace(
        get_json=requests.__getitem__,
        get_utf8_bytes=lambda key: json.dumps(replies[key]).encode(),
    )
    return saved, replies, requests, store, expected


def test_each_reply_is_bound_to_the_corresponding_request_and_revision():
    saved, replies, _, store, expected = _steps()
    assert receipts._witnesses(store, saved, replies) == expected
    replies["2"]["result"]["events"].reverse()
    actual = receipts._witnesses(store, saved, replies)
    assert actual[0] == expected[0]
    assert actual[1][:-1] == expected[1][:-1] and actual[1][-1] != expected[1][-1]


@pytest.mark.parametrize(
    "damage", ["revision", "sequence", "kind", "steps", "id", "bool", "duplicate", "order",
               "missing", "extra", "wrong-parent", "no-parent"]
)
def test_inconsistent_reply_evidence_is_rejected(damage):
    saved, replies, requests, store, _ = _steps()
    header = saved[0][2]
    keys = list(replies)
    if damage == "revision":
        saved[0] = ("rev-000000", saved[0][1], header)
    elif damage == "sequence":
        header["sequence"] += 1
    elif damage == "kind":
        header["kind"] = "restore"
    elif damage == "steps":
        header["steps"].append("input-2")
    elif damage == "id":
        replies["1"]["command_id"] = "other"
    elif damage == "bool":
        replies["1"]["request"]["explicit_confirmation"] = 1
    elif damage == "duplicate":
        requests["input-2"]["command"]["command_id"] = "1"
        replies["2"]["command_id"] = "1"
        replies["2"]["request"] = copy.deepcopy(requests["input-2"])
    elif damage in {"wrong-parent", "no-parent"}:
        command = requests["input-1"]["command"]
        if damage == "no-parent":
            del command["expected_saved_head"]
        else:
            command["expected_saved_head"] = "other"
        replies["1"]["request"] = copy.deepcopy(requests["input-1"])
    elif damage == "order":
        keys.reverse()
    elif damage == "missing":
        keys.pop()
    else:
        keys.append("1")
    with pytest.raises(ValueError):
        receipts._witnesses(store, saved, keys)


def _boundary():
    from beta_engine.experiment_gen2.l2 import TOUR_KEY
    from beta_engine.experiment_gen2.l5store import ClosedSeq
    from beta_engine.experiment_gen2.runtime_l5 import GENESIS, acc_fold

    name = "tour.receipts"
    seq = ClosedSeq(name, 1, tail=["segment"])
    segment = {"kind": "g2.l5.segment.v1", "seq": name, "start": 0, "elements": ["old"]}
    part = {
        "base": 1, "count": 2, "closed_root": seq.root,
        "closed_acc": acc_fold(GENESIS, ["old"]),
        "window": ["active"], "acc": acc_fold(GENESIS, ["old", "active"]),
    }
    objects = {
        "summary": {"closed": {name: seq.to_json()}},
        "tour": {"seqs": {name: part}},
        "segment": segment,
    }
    store = SimpleNamespace(get_json=objects.__getitem__)
    header = {"summary": "summary", "components": {TOUR_KEY: "tour"}}
    return store, header, part, segment


@pytest.mark.parametrize("damage", [None, "base", "count", "closed_root", "closed_acc", "acc", "window", "old"])
def test_verify_closed_prefix_and_active_window_before_reading_any_receipt(damage):
    store, header, part, segment = _boundary()
    if damage is None:
        assert receipts._receipt_digests(store, header) == (["old"], ["active"])
        return
    if damage == "old":
        segment["elements"] = ["substitute"]
    elif damage == "window":
        part["window"] = ["substitute"]
    else:
        part[damage] = 77
    with pytest.raises(ValueError, match="receipt sequence"):
        receipts._receipt_digests(store, header)
