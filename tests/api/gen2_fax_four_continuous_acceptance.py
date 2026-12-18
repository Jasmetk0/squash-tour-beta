"""One warm native writer across already-reviewed generated FAX milestones.

No sourced player/draw values are authored here. The exact isolated Stage 9
fixture and source document review must exist before this harness can open it.
"""

import argparse
import json
import resource
import time
from contextlib import closing
from hashlib import file_digest
from pathlib import Path

from beta_engine.experiment_gen2.fax_four_opening_review import FaxFourOpeningReview
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.l5store import L5Store


def _sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _pinned_roots(path):
    if path is None:
        return {}
    roots = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        count, *parts = line.split()
        if count.isdecimal() and len(parts) == 8:
            roots[int(count)] = parts[-3], parts[-2]
    if set(roots) != set(range(10, 34)):
        raise ValueError(
            "Compare only against a complete independently produced W1-through-W3 publication trace"
        )
    return roots


def run(database, review_path, expected_sha, stop, strict_roots=None):
    configure_internal_runtime()
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.fax_four_w1_draw import four_w1_adoption_inputs
    from beta_engine.experiment_gen2.fax_four_w2_draw import four_w2_adoption_inputs
    from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported

    database = database.resolve(strict=True)
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = database.with_name(database.name + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            raise ValueError("The exact generated opening must be closed")
    if _sha(database) != expected_sha:
        raise ValueError("Generated source does not match the reviewed primary hash")
    review = FaxFourOpeningReview.model_validate_json(review_path.read_bytes())
    head = review.inspect(database)
    if head != (review.frame_revision, review.frame_root):
        raise ValueError("Continuous benchmark starts only at the reviewed inert frame")
    roots = _pinned_roots(strict_roots)
    editions = [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 5)]
    start = time.monotonic()
    action_wall = []
    matches = {}

    with closing(L5Store(database, run_id=review.run_id)) as store:
        with closing(review.open(store, expected_head=head)) as rt:
            startup = time.monotonic() - start
            while rt.header["sequence"] < stop:
                seq = rt.header["sequence"]
                edition, data = None, {}
                if 9 <= seq <= 11:
                    eid = editions[seq - 9]
                    data = next(
                        d for d in four_w1_adoption_inputs(rt) if d["event_id"] == eid
                    )
                    action = "adopt-saved-draw"
                elif seq in (22, 32):
                    action = "transition"
                elif seq == 23:
                    (data,) = four_w2_adoption_inputs(rt)
                    assert data["event_id"] == editions[3]
                    action = "adopt-saved-draw"
                elif seq in (20, 21, 31, 41):
                    action = "confirm-result"
                    edition = editions[{20: 0, 21: 1, 31: 2, 41: 3}[seq]]
                else:
                    action = "next-slot"
                name = f"synthetic-phase11c-{seq + 1}-{action}"
                command = CalendarTourCommand(
                    action=action,
                    command_id=name,
                    edition_id=edition,
                    data=data,
                    expected_saved_head=rt.head_id,
                    expected_checkpoint_fingerprint=rt.cp_fp,
                    expected_tour_fingerprint=rt.tour_fingerprint,
                    seed=231,
                    operator_label="Generated release test",
                    audit_reason="Reproduce existing reviewed four-edition fixture in isolated SQLite",
                )
                clock = time.monotonic()
                preview, *_ = rt.preview(command)
                out = rt.execute(
                    {
                        "command": command.model_dump(mode="json"),
                        "expected_preview_fingerprint": preview["preview_fingerprint"],
                        "explicit_confirmation": True,
                    }
                )
                rt.save("saved-" + name)
                action_wall.append(time.monotonic() - clock)
                assert rt.header["sequence"] == seq + 1 and not rt.pending
                if seq + 1 in roots:
                    assert (rt.head_id, rt.head_root) == roots[seq + 1], (
                        seq + 1,
                        rt.head_root,
                    )
                for match_id in out.get("match_ids", []):
                    assert match_id not in matches
                    match = rt.match_detail(match_id)
                    matches[match_id] = (
                        int(bool(getattr(match.result.rally_log, "events", ()))),
                        len(getattr(match.result.rally_log, "events", ())),
                    )
                print(
                    f"saved {seq + 1} {action} {rt.head_id} {rt.head_root}", flush=True
                )

            tip = rt.head_id, rt.head_root
            if stop == 42:
                # The completed sporting window cannot infer further Editions.
                cmd = command.model_copy(
                    update={
                        "action": "transition",
                        "command_id": "forbidden-w4-probe",
                        "edition_id": None,
                        "data": {},
                        "expected_saved_head": rt.head_id,
                        "expected_checkpoint_fingerprint": rt.cp_fp,
                        "expected_tour_fingerprint": rt.tour_fingerprint,
                    }
                )
                try:
                    rt.preview(cmd)
                except G2Unsupported:
                    pass
                else:
                    raise AssertionError("Bounded same-runtime witness must refuse W4")
                assert not rt.pending and (rt.head_id, rt.head_root) == tip
        assert store.db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert store.db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 0
    warm_wall = time.monotonic() - start
    before = _sha(database)
    mapping = database.stat()
    with closing(
        L5Store.inspection_reader(
            database, review.run_id, (mapping.st_dev, mapping.st_ino)
        )
    ) as store:
        store.db.execute("PRAGMA query_only=ON")
        with closing(review.open(store, expected_head=tip)) as replay:
            assert (replay.head_id, replay.head_root, replay.header["sequence"]) == (
                *tip,
                stop,
            )
    assert _sha(database) == before
    return {
        "sequence": stop,
        "setup_revisions": 9,
        "independent_commands": stop - 9,
        "head": tip[0],
        "root": tip[1],
        "source_sha256": expected_sha,
        "saved_sha256": before,
        "bytes": mapping.st_size,
        "initial_open_s": round(startup, 3),
        "warm_wall_s": round(warm_wall, 3),
        "write_steps_s": round(sum(action_wall), 3),
        "elapsed_s": round(time.monotonic() - start, 3),
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "matchups": len(matches),
        "played": sum(played for played, _ in matches.values()),
        "rallies": sum(rallies for _, rallies in matches.values()),
        "exact_trace_edges": len(roots),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db",
        type=Path,
        required=True,
        help="Disposable copy of sealed generated Stage 9",
    )
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--stop-sequence", type=int, choices=(33, 42), default=42)
    parser.add_argument(
        "--compare-trace", type=Path, help="Optional same-input cold-step reference run"
    )
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                args.db,
                args.review,
                args.sha256,
                args.stop_sequence,
                args.compare_trace,
            )
        ),
        flush=True,
    )
