"""Replay two recorded initial-world revision IDs with every other identity held fixed."""

import json
import os
import resource
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing
from hashlib import blake2b, sha256
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

from beta_engine.api import deps
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import COMPONENT_KEY
from tests.api.test_calendar_continuation_flow import root, save_continuation
from tests.api.test_calendar_population_sporting_checkpoint import play, prepare, save
from tests.api.test_calendar_sporting_week_flow import advance, weekly_command
from tests.api.test_saved_revision_history_api import ApiServer, _request

WITNESS = json.loads(Path(__file__).with_name("development.json").read_text())
ORIGINAL = deps._new_product_entity_id


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


class Ids:
    """The real API formatter still creates every ID. Only its UUID source is controlled."""

    def __init__(self, head):
        self.head = UUID(hex=head.removeprefix("saved-revision-"))
        assert self.head.version == 4 and head == f"saved-revision-{self.head.hex}"
        self.position = None
        self.stream = []

    def __call__(self, kind):
        index = len(self.stream)
        if self.position is None and kind == "saved-revision":
            self.position = index
            value = self.head
        else:
            value = UUID(bytes=sha256(f"identity/{kind}/{index}".encode()).digest()[:16], version=4)
        with patch.object(deps, "uuid4", lambda: value):
            result = ORIGINAL(kind)
        assert result == f"{kind}-{value.hex}"
        self.stream.append(result)
        return result


def components(path):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        rows = db.execute("SELECT sequence, revision_id, payload_json FROM branch_saved_revisions "
                          "ORDER BY sequence").fetchall()
    assert [s for s, _, _ in rows] == list(range(1, 6))
    result = [json.loads(raw)["content"][COMPONENT_KEY] for _, _, raw in rows[3:]]
    for component in result:
        assert digest(component["state"]) == component["fingerprint"]
    return result, {
        "ids": [rid for _, rid, _ in rows],
        "payload_sha256": [sha256(raw.encode()).hexdigest() for _, _, raw in rows],
    }


def verify(checkpoints, expected):
    opening, second = checkpoints
    before, after = opening["state"], second["state"]
    assert opening["fingerprint"] == expected["opening_checkpoint_sha256"]
    assert before["source_saved_head"] == expected["opening_source_saved_head"]
    assert before["source_knockout_fingerprint"] == expected["opening_source_knockout_fingerprint"]
    assert digest(before["players"]) == expected["opening_players_sha256"]
    fields = {"source_saved_head", "source_knockout_fingerprint"}
    assert digest({k: v for k, v in before.items() if k not in fields}) == expected[
        "opening_state_except_two_source_fields_sha256"
    ]
    event, = after["week_events"]
    assert event["source_checkpoint_fingerprint"] == opening["fingerprint"]
    assert digest(event["policy"]) == expected["policy_sha256"] and event["seed"] == expected["seed"]
    assert event["developed_players_fingerprint"] == expected["W2_developed_players_sha256"]
    assert digest(after["players"]) == event["recovered_players_fingerprint"] == expected["W2_recovered_players_sha256"]
    parts = event["policy"]["policy_id"], opening["fingerprint"], event["seed"], expected["player"], expected["attribute"]
    value = "|".join(map(str, parts))
    assert value == expected["hash_input"]
    draw = int.from_bytes(blake2b(value.encode(), digest_size=8).digest(), "big") % expected["modulus"]
    assert draw == expected["roll"]
    values = []
    for state in (before, after):
        player, = [p for p in state["players"] if p["player_id"] == expected["player"]]
        values.append(dict(player["attributes"])[expected["attribute"]])
    assert values == [expected["week_1"], expected["week_2"]]
    assert values[1] == values[0] + int(draw < expected["threshold"])
    return {
        "opening_fingerprint": opening["fingerprint"], "week_two_fingerprint": second["fingerprint"],
        "recovered_players_sha256": event["recovered_players_fingerprint"], "draw": draw,
        "attribute": expected["attribute"], "week_values": values,
    }


def prepare_leg(path, expected):
    server = ApiServer(database_url=f"sqlite:///{path}")
    try:
        with server:
            repo, head = prepare(server, RunCalendar(52, 52, 2030, 3))
            assert head == expected["opening_source_saved_head"]
            match, _ = play(server, head)
            opening = save(server, match)
            code, view = _request("GET", root(server))
            assert code == 200 and view["saved_head_revision_id"] == opening["revision_id"]
            transition, _ = advance(server, weekly_command(view))
            week = save_continuation(server, transition)
            code, view = _request("GET", root(server))
            assert code == 200 and view["saved"] and view["saved_head_revision_id"] == week["revision_id"]
            assert view["sporting_week"]["week"] == 2
            for rid in (head, opening["revision_id"], week["revision_id"]):
                assert repo.verify_branch_saved_revision_hash(revision_id=rid)
            receipts = [record["payload"]["content"][COMPONENT_KEY] for record in (opening, week)]
    finally:
        server.app.state.runtime.repository._engine.dispose()
    assert not server.thread.is_alive()
    checkpoints, saved = components(path)
    assert checkpoints == receipts
    return {"saved": saved, "inspection_sha256": digest(view), **verify(checkpoints, expected)}


def leg(label):
    expected = WITNESS["observations"][label]
    source = Ids(expected["opening_source_saved_head"])
    with tempfile.TemporaryDirectory() as folder, patch.object(deps, "_new_product_entity_id", source):
        result = prepare_leg(Path(folder) / "experiment.db", expected)
    assert source.position is not None
    assert len(source.stream) == len(set(source.stream))
    assert result["saved"]["ids"][2] == source.stream[source.position]
    return {"witness": label, "provider_calls": source.stream, "position": source.position, **result}


def differences(left, right):
    return [i for i, pair in enumerate(zip(left, right, strict=True)) if pair[0] != pair[1]]


def compare():
    left, right, retry = [leg(role) for role in ("unscored", "scored", "unscored")]
    assert left == retry
    position = left["position"]
    assert position == right["position"]
    assert differences(left["provider_calls"], right["provider_calls"]) == [position]
    assert differences(left["saved"]["ids"], right["saved"]["ids"]) == [2]
    assert differences(left["saved"]["payload_sha256"], right["saved"]["payload_sha256"]) == [3, 4]
    assert left["week_values"] != right["week_values"]
    return [left, right, retry]


if __name__ == "__main__":
    assert not any(k.startswith(("BETA_ENGINE_", "GLOBAL_SLOT_", "PYTEST_")) for k in os.environ)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    assert commit == WITNESS["commit"]
    assert not subprocess.check_output(["git", "status", "--porcelain"])
    start = time.perf_counter()
    reports = compare()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    assert not subprocess.check_output(["git", "status", "--porcelain"])
    print(json.dumps({
        "commit": commit, "probe_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "method": "Fresh W52 synthetic HTTP and SQLite through Saved W2 in each leg. The labels "
                  "identify recorded A2 UUIDs. No follow-up tournament has begun. All generated "
                  "IDs except the initial-world revision were held fixed. Payload hashes cover "
                  "exact UTF-8 payload_json in order. No insertion timestamps are compared.",
        "legs": reports, "diagnostic_only": {
            "wall_after_import_s": time.perf_counter() - start, "user_s": usage.ru_utime,
            "sys_s": usage.ru_stime, "maxrss_kib": usage.ru_maxrss,
            "inblock": usage.ru_inblock, "oublock": usage.ru_oublock,
        },
    }, indent=2))
