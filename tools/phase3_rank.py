"""Synthetic ranking-input-only scaling. No simulated matches or season claims."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import sys
import time

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingResult, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

CLOCK = RunCalendar(61, 31, 2000, 26)
BASES = (80, 400, 2000)
DB = Path("rank-fixture.sqlite")
INDEX = Path("rank-index.json")


def week(ordinal):
    position = CLOCK.position_at_ordinal(ordinal)
    return CalendarRankingWeek(season_index=position.season_index, week=position.season_week)


PLAYERS = tuple(CalendarRankingPlayer(player_id=f"hráč-{i:04d}", tie_break_token=f"tie-{i:04d}",
                                      tour_entry_week=week(0)) for i in reversed(range(1040)))


def results(index, *, live=False):
    ordinal = index * 61 // 80 + 1
    eid = f"T-{(index * 1337) % 5003:04d}" if not live else f"T-1240-A{index:04d}"
    for i in reversed(range(52)):
        pid = PLAYERS[(i + index * 53) % len(PLAYERS)].player_id
        yield CalendarRankingResult(
            edition_id=eid, player_id=pid,
            source_fingerprint=hashlib.sha256((eid + pid).encode()).hexdigest(),
            completed_week=week(ordinal), first_publication_week=week(ordinal + 1),
            qualification_points=i % 2, main_points=(index * 19 + i) % 501, validity_weeks=61,
        )


def prepare():
    rows, records = [], {}
    with closing(L5Store(DB, create=True)) as store:
        seq = ClosedSeq("tour.results")
        store.db.execute("BEGIN")
        for index in range(max(BASES) + 2):
            new = tuple(results(index))
            rows.extend(new)
            data = {"calendar": CLOCK.to_metadata(), "edition_id": new[0].edition_id,
                    "results": [x.model_dump(mode="json") for x in new]}
            digest = store.put_blob(u_text(data))
            seq.append(store, [digest], [], start=seq.base)
            length = index + 1
            if any(length in (base, base + 1, base + 2) for base in BASES):
                target = week(length * 61 // 80 + 3)
                candidate = calculate_calendar_official_ranking(
                    run_id="run", branch_id="branch", run_calendar=CLOCK, week=target,
                    policy=OfficialRankingPolicy(policy_id="policy"), players=PLAYERS,
                    results=(*rows, *results(length, live=True)))
                records[length] = [seq.to_json(), candidate.input_fingerprint]
                print("REFERENCE", length, candidate.input_fingerprint, len(candidate.rows), flush=True)
        store.db.commit()
    INDEX.write_text(json.dumps(records))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def make_seq(records, count):
    data = records[str(count)][0]
    return ClosedSeq("tour.results", data["base"], data["pages"], data["tail"])


def extend(seq, records, count):
    src = make_seq(records, count)
    seq.base, seq.pages, seq.tail = src.base, src.pages, src.tail


def inputs(count):
    return {"run_calendar": CLOCK, "players": PLAYERS, "results": (*results(count, live=True), *results(count - 1))}


def timed(rt, records, count, repeats):
    kwargs = inputs(count)
    expected = records[str(count)][1]
    wall, cpu = time.perf_counter(), time.process_time()
    for _ in range(repeats):
        assert rt.ranking_input(kwargs) == expected
    return {"wall": (time.perf_counter() - wall) / repeats,
            "cpu": (time.process_time() - cpu) / repeats}


def measure(label, count):
    os.environ["G2_RANK_PAGES"] = "1" if label.startswith("D") else "0"
    before = sha(DB)
    records = json.loads(INDEX.read_bytes())
    with closing(L5Store(DB)) as store, closing(L5Runtime(store, "run", "branch")) as rt:
        seq = make_seq(records, count)
        rt.closed["tour.results"] = seq
        cold = timed(rt, records, count, 1)
        warm = timed(rt, records, count, 6)
        changes = []
        for n in (count + 1, count + 2):
            extend(seq, records, n)
            changes.append(timed(rt, records, n, 1))
        assert not store.db.total_changes
        report = {"arm": label, "editions": count, "awards": count * 52, "players": len(PLAYERS),
                  "cold": cold, "warm": warm, "append": changes, "db_bytes": DB.stat().st_size,
                  "input": before, "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    assert sha(DB) == before
    print("RANK", json.dumps(report), flush=True)
    Path(f"rank-results/{label}-{count}.json").write_text(json.dumps(report, indent=2))


def negative():
    os.environ["G2_RANK_PAGES"] = "1"
    records = json.loads(INDEX.read_bytes())
    path = Path("rank-corruption.sqlite")
    shutil.copyfile(DB, path)
    with closing(L5Store(path)) as store, closing(L5Runtime(store, "run", "branch")) as rt:
        seq = make_seq(records, 80)
        rt.closed["tour.results"] = seq
        timed(rt, records, 80, 1)
        old = rt._rank_fragments
        extend(seq, records, 81)
        timed(rt, records, 81, 1)
        assert all(rt._rank_fragments.entries[k] is v for k,v in old.entries.items())
        rt.closed["tour.results"] = make_seq(records, 80)
        timed(rt, records, 80, 1)
        assert not any(rt._rank_fragments.entries[k] is v for k,v in old.entries.items())
        digest = seq.element_digests(rt.sink)[0]
        rt.sink.pending[digest] = "changed"
        try:
            rt.ranking_input(inputs(80))
        except G2IntegrityError:
            pass
        else:
            raise AssertionError("corrupt draft accepted")
        rt.sink.pending.clear()
        with closing(sqlite3.connect(path)) as writer, writer:
            writer.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"tamper", digest))
        try:
            rt.ranking_input(inputs(80))
        except G2IntegrityError:
            pass
        else:
            raise AssertionError("corrupt old award accepted")
    print("RANK_VERIFIED prefix-reuse restore altered-draft external-body", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    elif sys.argv[1] == "negative":
        negative()
    else:
        measure(sys.argv[1], int(sys.argv[2]))
