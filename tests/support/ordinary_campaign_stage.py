"""One isolated checkpoint of the existing two-season synthetic campaign per invocation."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from time import perf_counter

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import (
    _before_rollover, _campaign, _check_publication, _cold_campaign_view, _create,
)
from tests.support.gen2_native import NativeCareer
from tests.support.ordinary_template_season_runner import _planned_slot_counts

# Half-open linear weeks. W1 only freezes the calendar for the short probe.
# Stop after the first Draw, Q and Main separately. Previously completed
# W26 and later checkpoints still have the same cumulative match counts.
# Split the later legs at S2 W13, W39 and W51. Keep both existing
# season boundaries and the original S2 W26 checkpoint readable.
STOPS = (1, 2, 9, 10, 11, 26, 53, 65, 78, 91, 103, 105)


def preflight(request):
    document = compile_native_template_package(request)
    portfolio = _read_edition_document(document.entities, request.calendar, document.explicit_scope)
    specs = portfolio.editions
    slots = _planned_slot_counts(specs, ())
    fields = [s for s in specs if s.shape.main_entrants == 128]
    assert len(specs) == 10 and len(fields) == 8
    for season in (0, 1):
        assert sum(s.week.season_index == season for s in fields) == 4
    assert all(s.first_play.season_index == s.week.season_index for s in specs)
    early, = [s for s in fields if s.first_play.ordinal == 55]
    dates = early.dates()
    assert dates["main_open"].ordinal == 50 and dates["ranking_publication_week"].ordinal == 51
    counts = [sum(n for w in slots if a <= w < b for _, n in slots[w])
              for a, b in zip(STOPS, STOPS[1:])]
    assert counts == [0, 0, 112, 127, 248, 478, 239, 248, 239, 168, 127]
    assert sum(counts) == sum(s.shape.population - 1 for s in specs) == 1986
    first, = [s for s in fields if s.first_play.ordinal == 8]
    assert first.draw_week.ordinal == 7
    return {"source": document.source_fingerprint, "matches": counts,
            "early": early.edition_id, "first": first.edition_id}


def _checked_index(record, plan, *, replay_only=False):
    if type(record.get("week")) is not int or record["week"] not in STOPS:
        raise ValueError("Unknown checkpoint boundary")
    index = STOPS.index(record["week"])
    if replay_only and index != len(STOPS)-1:
        raise ValueError("Replay requires the final boundary")
    if record["source"] != plan["source"] or not index or (index == len(STOPS)-1 and not replay_only):
        raise ValueError("Wrong campaign or no further segment")
    _validate_results(record, sum(plan["matches"][:index]))
    return index


def _validate_match_ids(matches, expected):
    if (not isinstance(matches, list) or not all(isinstance(mid, str) and mid for mid in matches)
            or len(matches) != len(set(matches)) or len(matches) != expected):
        raise ValueError("Checkpoint match history differs from the plan")


def _validate_results(record, expected):
    _validate_match_ids(record.get("matches"), expected)
    if record["week"] >= 53 and not record.get("prior_entry"):
        raise ValueError("Missing prior-season Entry evidence")


def _check_saved_boundary(career, record, frame):
    saved = RunWeekPosition.model_validate_json(json.dumps(frame["week"]))
    position = saved.ordinal + 1, saved.calendar.to_metadata()
    owner = frame["run_id"], frame["branch_id"]
    if position != (record["week"], record["opening"]["calendar"]) or owner != (career.run, career.source):
        raise ValueError("Checkpoint does not match the Saved Run boundary")


def _checkpoint_header(store, career, record):
    revision, root = store.branch_head(career.run, career.source)
    if revision != record["head"] or ("saved_root" in record and root != record["saved_root"]):
        raise ValueError("Checkpoint does not match the Saved head")
    return root, store.read_header(career.run, revision, root)


def _saved_root(career, record):
    with closing(L5Store(str(career.database), run_id=career.run)) as store:
        root, header = _checkpoint_header(store, career, record)
        frame = json.loads(store.get_blob(header["components"][TOUR_KEY]))["frame"]
        _check_saved_boundary(career, record, frame)
        if "tour_fingerprint" in record and header["tour_fingerprint"] != record["tour_fingerprint"]:
            raise ValueError("Checkpoint does not match the Saved Tour")
        if store.db.execute("SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (career.source,)).fetchone():
            raise ValueError("Checkpoint has pending commands")
        return root


def _checkpoint_files(previous, replay_only):
    manifest = previous / ("replay-ready.json" if replay_only else "checkpoint.json")
    database = previous / "career.sqlite"
    message = "Use a private checkpoint directory with regular files"
    if previous.resolve() != previous.absolute():
        raise ValueError(message)
    if not all(path.is_file() for path in (manifest, database)):
        raise ValueError(message)
    sidecars = [previous / ("career.sqlite"+suffix) for suffix in ("-wal", "-shm", "-journal")]
    if any(path.is_symlink() for path in (manifest, database, *sidecars)):
        raise ValueError(message)
    return manifest, database


def _read_manifest(manifest, replay_only):
    record = json.loads(manifest.read_text(encoding="utf-8"))
    checksum = record.pop("manifest_sha256", None)
    if replay_only or "saved_root" in record or checksum is not None:
        if not record.get("saved_root") or canonical_hash(record) != checksum:
            raise ValueError("Checkpoint manifest changed")
    return record


def _backup(source, dest):
    copied = NativeCareer(dest / "career.sqlite", source.opening)
    with closing(source.sqlite()) as db, closing(sqlite3.connect(copied.database)) as target:
        db.backup(target)
    return copied


def _copy_checkpoint(previous, dest, plan, *, replay_only=False):
    manifest, database = _checkpoint_files(previous, replay_only)
    record = _read_manifest(manifest, replay_only)
    index = _checked_index(record, plan, replay_only=replay_only)
    if replay_only and (record.get("root_replay") is not False or not record.get("tour_fingerprint")):
        raise ValueError("Missing pre-Replay Tour evidence")
    copied = _backup(NativeCareer(database, record["opening"]), dest)
    _saved_root(copied, record)
    if record["week"] == 9:
        _verify_first_draw_copy(copied, record, plan["first"])
    return copied, record, index


def _first_draw(view, eid, ranking):
    binding, = [row["canonical_binding"] for row in view["state"]["editions"]
                if row["edition"]["edition_id"] == eid]
    inputs = binding["draw_input"]
    assert inputs["event_id"] == eid and inputs["ranking_snapshot_fingerprint"] == ranking
    direct = set(inputs["direct_main_player_ids"])
    wild = set(inputs["wild_card_player_ids"])
    qualifying = set(inputs["qualification_player_ids"])
    q_wild = set(inputs["qualification_wild_card_player_ids"])
    assert (len(direct), len(wild), len(qualifying), len(q_wild)) == (104, 8, 128, 8)
    assert q_wild <= qualifying and len(direct | wild | qualifying) == 240
    assert (len(inputs["main_seed_player_ids"]), len(inputs["qualification_seed_player_ids"])) == (32, 32)
    return canonical_hash(inputs)


def _verify_first_draw_copy(career, record, first):
    proof = record.get("first_draw", {})
    if proof.get("edition") != first or not proof.get("ranking"):
        raise ValueError("Missing first Draw evidence")
    with career.serve(startup_timeout=120) as tour:
        view = tour.view()
    if (view["saved_head_revision_id"] != record["head"]
            or view["tour_fingerprint"] != record["tour_fingerprint"]
            or _first_draw(view, first, proof["ranking"]) != proof.get("draw_input")):
        raise ValueError("Copied Draw differs from the original cold checkpoint")


def _check_boundary(career, request, receipt, record):
    week = record["week"]
    if week in (53, 105):
        items = [i for i in request.editions if i.source.schedule.main[-1].week.ordinal < week-1]
        _check_publication(career, items, receipt, set(record["matches"]), week-1)
    else:
        with career.serve(startup_timeout=120) as tour:
            cold = _cold_campaign_view(tour) if week >= 53 else tour.view()
        assert cold["saved_head_revision_id"] == record["head"]
        assert cold["tour_fingerprint"] == receipt["tour_fingerprint"]
        if week == 9:
            eid, = receipt["draw_rankings"]
            ranking = receipt["draw_rankings"][eid]
            digest = _first_draw(cold, eid, ranking)
            record["first_draw"] = {"edition": eid, "ranking": ranking, "draw_input": digest}


def _write_manifest(dest, name, record):
    signed = dict(record, manifest_sha256=canonical_hash(record))
    draft = dest / (name + ".pending")
    draft.write_text(json.dumps(signed, sort_keys=True), encoding="utf-8")
    draft.rename(dest / name)


def _finish(dest, started, career, request, result, record):
    _check_boundary(career, request, result, record)
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    record["tour_fingerprint"] = result["tour_fingerprint"]
    record["saved_root"] = _saved_root(career, record)
    record["elapsed_seconds"] = perf_counter()-started
    record["database_bytes"] = career.database.stat().st_size
    record["root_replay"] = False
    if record["week"] == STOPS[-1]:
        # A timed-out audit must never certify a checkpoint. Preserve the final
        # simulation and its independent cold check for a replay-only copy.
        _write_manifest(dest, "replay-ready.json", record)
        replay_started = perf_counter()
        _replay_from_root(career, result, timeout=3600)
        record["replay_seconds"] = perf_counter()-replay_started
        _saved_root(career, record)
        record["root_replay"] = True
        record["elapsed_seconds"] = perf_counter()-started
    _write_manifest(dest, "checkpoint.json", record)
    return {"week": record["week"], "matches": len(record["matches"]), "head": record["head"],
            "root_replay": record["root_replay"], "seconds": record["elapsed_seconds"],
            "database_bytes": record["database_bytes"], "replay_seconds": record.get("replay_seconds")}


def _managed_opening(dest, request, plan):
    """Take a private W1 backup after the managed server has stopped."""
    from tests.support.gen2_managed import call, create, route, serve_managed

    root = dest / "managed"
    key = "synthetic-w52-atp-two-seasons-v1"
    with serve_managed(root) as (client, _, __):
        profile = call(client, "GET", f"/admin/gen2/profiles/{key}", 200).json()
        assert profile["source_fingerprint"] == plan["source"]
        run = create(client, "Synthetic native W52", key, "campaign-start")
        birth = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert run["profile_id"] == key and birth["saved"]
    database, = root.rglob("career.sqlite")
    opening = dict(run_id=run["run_id"], branch_id=run["branch_id"], profile_id=key,
                   revision_id=birth["saved_head_revision_id"], calendar=request.calendar.to_metadata())
    copied = _backup(NativeCareer(database, opening), dest)
    _saved_root(copied, dict(head=copied.root, week=1, opening=opening,
                             tour_fingerprint=birth["tour_fingerprint"]))
    return copied


def _play_checkpoint(career, request, record, plan, index):
    end = STOPS[index+1]
    result = _play_segment(career, request, record["week"], end, record["head"])
    ids = result["matches"]
    assert len(ids) == len(set(ids)) == plan["matches"][index]
    assert set(ids).isdisjoint(record["matches"])
    if end == 9:
        assert set(result["draw_rankings"]) == {plan["first"]} and not ids
    if end == 53:
        record["prior_entry"] = _before_rollover(result, plan["early"])
    if end == 65:
        assert result["draw_rankings"][plan["early"]] == record["prior_entry"]
    # _copy_checkpoint already authenticated the parent revision and root.
    # A new segment has a new head. Only a Replay retry must keep its old root.
    record.pop("saved_root", None)
    record.update(week=end, head=result["saved_head_revision_id"], matches=record["matches"] + ids)
    return result


def _check_sources(previous, retry_replay, managed):
    if not __debug__:
        raise RuntimeError("The campaign needs active verification assertions")
    if managed and (previous is not None or retry_replay is not None):
        raise ValueError("Managed creation requires a fresh campaign")
    if retry_replay is not None and previous is not None:
        raise ValueError("Choose either a new segment or a Replay retry")


def _start_campaign(dest, request, plan, managed):
    career = _managed_opening(dest, request, plan) if managed else _create(dest, request, players=592)
    record = {"source": plan["source"], "opening": career.opening, "head": career.root,
              "week": 1, "matches": []}
    return career, record, 0


def advance(dest, previous=None, *, retry_replay=None, managed=False):
    _check_sources(previous, retry_replay, managed)
    started = perf_counter()
    request = _campaign()
    plan = preflight(request)
    dest = dest.absolute()
    dest.mkdir(mode=0o700, exist_ok=False)
    if retry_replay is not None:
        career, record, _ = _copy_checkpoint(retry_replay.absolute(), dest, plan, replay_only=True)
        result = dict(saved_head_revision_id=record["head"], tour_fingerprint=record["tour_fingerprint"])
        return _finish(dest, started, career, request, result, record)
    if previous is None:
        career, record, index = _start_campaign(dest, request, plan, managed)
    else:
        career, record, index = _copy_checkpoint(previous.absolute(), dest, plan)
    result = _play_checkpoint(career, request, record, plan, index)
    return _finish(dest, started, career, request, result, record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--managed", action="store_true", help="start from an isolated managed W1 backup")
    source.add_argument("--previous", type=Path)
    source.add_argument("--retry-replay", type=Path, help="copy an interrupted final stage and rerun checks only")
    args = parser.parse_args()
    print(json.dumps(advance(args.destination, args.previous, retry_replay=args.retry_replay, managed=args.managed)))
