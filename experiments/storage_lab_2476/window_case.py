"""Cross-check five native Saved views using disposable, locally generated data only."""

from contextlib import closing
import json
from pathlib import Path
import subprocess
import tempfile

from .gen2_case import create_fixture, file_digest, freeze
from .probe import digest, require


def inspect_snapshot(path, run, pointer, position, previous, planned):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import history_lookup as h, runtime_l5 as l5

    @l5._sport_scope
    def scan(rt):
        def row(match, slot, edition):
            h.owned(rt, match)
            require((match.week.season_index, match.week.week) == (0, 4), "foreign week")
            return [match.match_id, slot, edition, digest(match.model_dump_json().encode())]

        def accept(event, origin):
            if not isinstance(event, GlobalSlot):
                return
            h.owned(rt, event)
            schedule = {m.match_id: m.edition_id for m in event.scheduled}
            require(len(schedule) == len(event.scheduled), "duplicate scheduled ID")
            for item in event.accepted:
                require(item.week == event.week, "slot week mismatch")
                observed.append([*row(item, event.number, schedule[item.match_id]), origin])

        observed = []
        # Full sequential control path. Do not select only segments known to the index.
        for key in rt.closed["cp.events"].element_digests(rt.store):
            raw = rt.store.get_utf8_bytes(key)
            with h._own_memos():
                accept(h.decode_checkpoint_event(raw, l5._event_model), "closed")
        for event in rt.cp.events:
            accept(event, "live")

        ids = [m[0] for m in planned]
        batch = rt.match_details(ids, saved_revision=position)
        expected = []
        for match, (mid, slot, edition) in zip(batch, planned, strict=True):
            require(mid == match.match_id, "out-of-order batch")
            require(match.result.rally_log.events and match.result.timeline_log
                    and match.result.stamina_log, "missing detail")
            expected.append(row(match, slot, edition))
        h.check_history_head(rt)
        return {"head": list(position), "week": [rt.cp.week.season_index, rt.cp.week.week],
                "owner": [run, pointer, rt.branch_id], "expected": expected, "observed": observed}

    initial = file_digest(path)
    st = path.stat()
    identity = (st.st_dev, st.st_ino)
    with closing(l5.L5Store.inspection_reader(str(path), run, identity, immutable=True)) as store:
        store.db.execute("PRAGMA query_only=ON")
        require(not store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone(), "draft")
        lineage = store.authenticated_lineage(run, pointer, expected_head=position)
        if previous is not None:
            require(lineage[1][:2] == previous, "not a direct child of the previous Save")
        owner = lineage[0][2].get("sporting_branch_id", pointer)
        with closing(l5.L5Runtime.open(store, run, owner, pointer=pointer, recover=False)) as rt:
            require((rt.head_id, rt.head_root) == position, "detached snapshot")
            result = scan(rt)
        store.assert_same_file()
    require(initial == file_digest(path), "snapshot changed")
    return result


def run_case(directory):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    copies = []

    def capture(career, view, slots):
        path = directory / f"snapshot-{len(copies)}.sqlite"
        planned = [(m["match_id"], slot, m["edition_id"]) for slot, group in slots.items() for m in group]
        position = freeze(career, view["saved_head_revision_id"], path)
        copies.append((path, position, planned))

    career, saved, _ = create_fixture(directory, capture=capture)
    require(len(copies) == 5 and copies[-1][1][0] == saved, "fixture did not finish")
    snapshots = []
    previous = None
    for path, position, planned in copies:
        snapshots.append(inspect_snapshot(path, career.run, career.source, position, previous, planned))
        previous = position

    # Only compact evidence from this process, never an arbitrary imported career.
    script = Path(__file__).with_name("window.cjs")
    answer = subprocess.run(["node", str(script), "--generated"], input=json.dumps(snapshots),
                            text=True, capture_output=True, timeout=30)
    require(answer.returncode == 0, answer.stderr)
    return json.loads(answer.stdout)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The engine fixture requires assertions")
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(run_case(Path(work).resolve()), indent=2))
