"""Increasing L5 result history plus full ranking calculation, not a played season.

A separate process calculates each reference over all historical results.
The measured processes maintain their own SQLite copy, publish a candidate,
close every newly added Edition and reconnect halfway through the sequence.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time

from phase3_rank import (
    CLOCK, PLAYERS, ClosedSeq, L5Runtime, L5Store, OfficialRankingPolicy,
    calculate_calendar_official_ranking, results, sha, u_text, week,
)
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot


SOURCE = Path("rank-source.sqlite")
REFERENCE = Path("rank-reference.json")
INITIAL = 2000
STEPS = 8


def publication(index):
    return index * 61 // 80 + 2


def publication_plan():
    count = INITIAL
    for target in range(publication(INITIAL), publication(INITIAL) + STEPS):
        before = count
        while publication(count) <= target:
            count += 1
        assert before < count
        yield target, before, count


def append(store, seq, batch):
    body = {"calendar": CLOCK.to_metadata(), "edition_id": batch[0].edition_id,
            "results": [x.model_dump(mode="json") for x in batch]}
    digest = store.put_blob(u_text(body))
    seq.append(store, [digest], [], start=seq.base)


def calculate(target, rows, previous):
    return calculate_calendar_official_ranking(
        run_id="run", branch_id="branch", run_calendar=CLOCK, week=week(target),
        policy=OfficialRankingPolicy(policy_id="policy"), players=PLAYERS,
        results=tuple(rows), previous=previous,
    )


def prepare():
    rows, reference, previous = [], {}, None
    with closing(L5Store(SOURCE, create=True)) as store:
        seq = ClosedSeq("tour.results")
        store.db.execute("BEGIN")
        for index in range(INITIAL):
            batch = tuple(results(index))
            append(store, seq, batch)
            rows.extend(batch)
        store.db.commit()
        reference["directory"] = seq.to_json()
    reference["sha"] = sha(SOURCE)
    for target, before, count in publication_plan():
        for index in range(before, count):
            rows.extend(results(index))
        previous = calculate(target, rows, previous)
        assert len(previous.rows) == len(PLAYERS)
        reference[str(target)] = [previous.input_fingerprint, previous.fingerprint]
        print("INDEPENDENT", target, count, len(rows), previous.fingerprint, flush=True)
    REFERENCE.write_text(json.dumps(reference))


def live_rows(target, count):
    # Validity is exactly 61 weeks for every result in this generator.
    return tuple(row for i in range(count) if target - publication(i) < 61 for row in results(i))


def measure_step(store, rt, previous, reference, plan):
    target, before, count = plan
    seq = rt.closed["tour.results"]
    assert seq.base == before
    start = time.perf_counter()
    rows = live_rows(target, count)
    official = calculate(target, rows, previous)
    rank_start = time.perf_counter()
    fingerprint = rt.ranking_input(dict(players=PLAYERS, run_calendar=CLOCK, results=rows))
    rank_wall = time.perf_counter() - rank_start
    current = official.model_copy(update={"input_fingerprint": fingerprint})
    assert [fingerprint, current.fingerprint] == reference[str(target)]
    # Actual SQLite appends and commit. This is not a Tour Save.
    store.db.execute("BEGIN")
    for index in range(before, count):
        append(store, seq, tuple(results(index)))
    store.db.commit()
    assert seq.base == count
    return current, dict(week=target, editions=count, rows=len(rows),
                         input=rank_wall, wall=time.perf_counter() - start)


def measure(label):
    reference = json.loads(REFERENCE.read_bytes())
    db = Path(f"{label}.sqlite")
    shutil.copyfile(SOURCE, db)
    assert sha(db) == reference["sha"]
    previous, measurements = None, []
    directory = reference["directory"]
    start, cpu = time.perf_counter(), time.process_time()
    plan = list(publication_plan())
    for segment in (plan[:4], plan[4:]):
        with closing(L5Store(db)) as store, closing(L5Runtime(store, "run", "branch")) as rt:
            if previous is not None:
                previous = CalendarOfficialRankingSnapshot.model_validate_json(previous.model_dump_json())
            seq = ClosedSeq("tour.results", **directory)
            seq.load(store)
            rt.closed["tour.results"] = seq
            for item in segment:
                previous, timing = measure_step(store, rt, previous, reference, item)
                measurements.append(timing)
            directory = seq.to_json()
    report = dict(arm=label, input=reference["sha"], final=previous.fingerprint,
                  elapsed=time.perf_counter() - start, cpu=time.process_time() - cpu,
                  digest=sum(row["input"] for row in measurements),
                  cold=sum(row["input"] for row in measurements[::4]),
                  rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  mode=os.environ["G2_RANK_PAGES"], publications=measurements)
    assert sha(SOURCE) == reference["sha"]
    db.unlink()
    print("DENSE_RANK", json.dumps(report), flush=True)
    Path(f"rank-evidence/{label}.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    else:
        measure(sys.argv[1])
