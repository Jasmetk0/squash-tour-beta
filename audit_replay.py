import pytest
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.domain.tournaments.calendar_tour import parse_tour_json, turn_pro_home_opportunities
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.application.fax_opening_week import restore_main_cuts

def _check_draw_contract(receipt, payload, scope):
    """Test the cutoff function with actual closed W1 evidence, not a played W5."""
    from copy import deepcopy

    from beta_engine.application.fax_first_live_qualification import _source
    from beta_engine.application.fax_live_entry_draw import live_draw_at_cutoff

    state = load_saved_run_package_state(payload, **scope)
    opening = load_saved_lifecycle(payload, **scope)[0]
    _, binding = _source(state, opening.week, joint=True)
    cutoff = dict(binding=binding, week=binding.timing.draw, slot_cursor=0)
    with pytest.raises(ValueError, match="Draw position"):
        live_draw_at_cutoff(receipt, **dict(cutoff, week=opening.week))
    with pytest.raises(ValueError, match="Draw position"):
        live_draw_at_cutoff(receipt, **dict(cutoff, slot_cursor=1))
    inputs, draw = live_draw_at_cutoff(receipt, **cutoff)
    assert (inputs, draw) == live_draw_at_cutoff(receipt, **cutoff)
    record = receipt["result"]["entry"]
    assert inputs.ranking_snapshot_fingerprint == binding.publication.fingerprint
    assert set(inputs.direct_main_player_ids) == set(record["field"]["direct_main_player_ids"])
    assert set(inputs.qualification_player_ids) == set(record["field"]["qualification_player_ids"])
    assert set(inputs.wild_card_player_ids) == set(record["wild_cards"]["original_wild_card_player_ids"])
    altered = deepcopy(receipt)
    altered["result"]["entry"]["submission_batch_fingerprint"] = "0" * 64
    with pytest.raises(ValueError, match="opening validation"):
        live_draw_at_cutoff(altered, **cutoff)
    print("008 draw contract", draw.fingerprint, "no live W5 asserted", flush=True)


def _reject_changed_receipt(payload, mutation):
    """Rehash the outer Tour on an in-memory copy. Replay must reject a changed cut."""
    from copy import deepcopy

    from beta_engine.infrastructure.db.calendar_native_competition import verify_competition_payload
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    content = payload["content"]
    checkpoint = parse_checkpoint_json(json.dumps(content["calendar_player_sporting_checkpoint"]["state"]))
    component = deepcopy(content["calendar_tour_authority"])
    entry = component["state"]["receipts"][0]["result"]["entry"]
    mutation(entry)
    component["fingerprint"] = canonical_hash(component["state"])
    changed = dict(payload, content=dict(content, calendar_tour_authority=component))
    with pytest.raises(ValueError, match="confirmation/result does not rebuild"):
        verify_competition_payload(changed, checkpoint)

"""Run in two independent processes, on a fresh artifact copy."""
import json
import sqlite3
import sys
from pathlib import Path

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_fax_native_opening import _restart, _http, _tour, _verify_native
from tests.api.test_fax_native_following import EVENTS, _play_week

directory = Path(sys.argv[1])
candidates = tuple(directory.rglob("pair.db"))
print("Input candidates", candidates)
db, = (p for p in candidates if p.parent.name.endswith("0"))
root = db.parent
with sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True) as conn:
    run, branch, head = conn.execute(
        "SELECT run_id,branch_id,revision_id FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1"
    ).fetchone()
scope = {"run_id": run, "branch_id": branch}
capture = directory / "w1-to-w2.json"
print("Physical input", scope, head)
config = json.loads((root / "fax-test-points-v1.json").read_text())
tables = {r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]}
from tests.api.test_fax_native_opening import _digest
before = _digest(root)
with _restart(root) as server:
    view = _http(_tour(server, scope))
    assert view["saved_head_revision_id"] == head
    payload = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head).payload
    receipt = view["state"]["receipts"][0]
    _check_draw_contract(receipt, payload, scope)
    signed = parse_tour_json(json.dumps(view["state"]))
    main = restore_main_cuts(signed)
    assert len(main) == 2
    entry = receipt["result"]["entry"]
    hosts = {h["host_country"] for h in entry["preannounced_hosts"]}
    hosts.add(entry["opening_public_event"]["host_country"])
    test_countries = hosts | {"TST"}
    opportunities = turn_pro_home_opportunities(signed, entry_position(signed.week.calendar, 1),
                                             {pid: pid for pid in test_countries})
    assert opportunities == {pid: True for pid in hosts}
    print("Only authenticated tournament hosts", sorted(hosts))
    for label, fn in [
        ("foreign ranking", lambda e: e["main_closures"][1].update(ranking_fingerprint="0"*64)),
        ("changed order", lambda e: e["field"]["qualification_player_ids"].reverse()),
        ("changed Main 011", lambda e: e["main_opening"].update(application_count=0)),
        ("changed host", lambda e: e["preannounced_hosts"][0].update(host_country="TST")),
        ("changed public event", lambda e: e["opening_public_event"].update(name="altered")),
    ]:
        _reject_changed_receipt(payload, fn)
        print("Rejected after rehash", label)
assert before == _digest(root)
print("Joint W1 intact", head, before.hex())
