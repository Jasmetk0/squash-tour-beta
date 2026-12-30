"""One leg only. No engine modules imported before the internal profile is set."""

import gc
import json
import os
import subprocess
import sys
import time
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path

from .compare import Trace, TraceLimit, digest, encode
from .oracle import check_match, check_ranking, check_round, require
from .scenario import valid
from .phases import measure, timed_step
from .native import NativeUnavailable, activate, verify_profile
from . import overlap


class Unsupported(Exception):
    pass


def hashes(rt, ids):
    return {mid: digest(rt.match_detail(mid).model_dump(mode="json")) for mid in ids}


def cold(path, inputs):
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store

    run, source, pointer, ids = inputs
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, source, pointer=pointer)) as rt,
    ):
        return [
            rt.head_id,
            rt.head_root,
            rt.cp_fp,
            rt.tour_fingerprint,
            hashes(rt, ids),
        ]


def negative(rt, op):
    expected = (
        "Nothing to Save"
        if op == "reject-save"
        else "Restore target is not an authenticated ancestor of this Branch HEAD"
    )
    before = rt.store.db.total_changes
    try:
        if op == "reject-save":
            rt.save("must-not-exist")
        else:
            rt.restore("absent", "must-not-exist")
    except ValueError as exc:
        require(str(exc) == expected, "different rejection")
    else:
        raise AssertionError("forbidden command accepted")
    require(rt.store.db.total_changes == before, "negative operation changed SQLite")
    return expected


def alter(payload, fault, op):
    """Observation mutations only. Never change an engine object."""
    if op == "semis" and fault in ("result", "rally", "order", "rng"):
        result = next(iter(payload["matches"].values()))["result"]
        rallies = result["rally_log"]["events"]
        if fault != "result" and len(rallies) < 2:
            raise Unsupported("rally control needs two events")
        if fault == "result":
            result["winner_player_id"] = result["loser_player_id"]
        elif fault == "rally":
            del rallies[1]
        elif fault == "order":
            rallies[:2] = rallies[:2][::-1]
        else:
            rallies[1]["rally_seed"] = str(int(rallies[1]["rally_seed"]) + 1)
    elif fault == "revision" and op == "week2":
        del payload["revision"]
    elif fault == "ranking" and op == "publish":
        payload["ranking"][0]["points"] += 1
    elif fault == "normalization" and op == "create":
        payload["owner"]["branch"] += " "
    elif fault == "event" and op == "schedule":
        payload["state"]["editions"] = []


class Cup:
    def __init__(self, path, case):
        self.path, self.case = path, case
        self.handles = ExitStack()
        self.steps = 0
        self.match_ids = []
        self.saved_matches = {}
        self.slot_count = self.rallies = self.matches = 0
        self.entrants = []
        self.finalists = []
        self.champion = None
        self.draw = self.source_head = None

    def close(self):
        self.handles.close()

    def reopen(self):
        from tests.support.gen2_legacy_rng import L5Runtime, L5Store

        self.close()
        self.store = self.handles.enter_context(
            closing(L5Store(self.path, run_id=self.run))
        )
        self.rt = self.handles.enter_context(
            closing(
                L5Runtime.open(self.store, self.run, self.source, pointer=self.pointer)
            )
        )

    def identity(self):
        rt = self.rt
        return [rt.head_id, rt.head_root, rt.cp_fp, rt.tour_fingerprint]

    def _open(self):
        from .cup import opening

        created, self.edition = opening(self.path, self.case)
        self.run = created["run_id"]
        self.source = self.pointer = created["branch_id"]
        self.reopen()
        require(
            self.rt.head_id == created["revision_id"]
            and self.rt.head_root == created["root"],
            "opening identity",
        )
        require(self.rt.world.weekly_rng == self.case["rng"], "persisted RNG")
        return created

    def _inspect(self, op):
        before = self.identity()
        if op in ("reject-save", "reject-restore"):
            result = negative(self.rt, op)
        elif op == "read":
            result = self.rt.events_total()
        elif op == "reopen":
            self.reopen()
            result = self.identity()
        else:
            self.close()
            args = [self.run, self.source, self.pointer, self.match_ids, self.steps]
            env = dict(os.environ, SQUASH_GEN2_PROFILE="off")
            env.pop("SQUASH_GEN2_PROFILE_SUPPLIED", None)
            for key in list(env):
                if key.startswith(("G2_", "SQUASH_GEN2_")) and key not in {
                    "SQUASH_GEN2_PROFILE",
                    "SQUASH_GEN2_NATIVE",
                    "SQUASH_GEN2_SLOT_WORKERS",
                }:
                    del env[key]
            result = json.loads(
                subprocess.check_output(
                    [
                        sys.executable,
                        "-B",
                        "-P",
                        "-S",
                        "-m",
                        __spec__.name,
                        op,
                        json.dumps(args),
                    ],
                    env=env,
                    timeout=60,
                    cwd=self.path.parent,
                )
            )
            if op == "restart":
                require(
                    result == [*before, self.saved_matches], "cold Saved match drift"
                )
            else:
                require(result["audit"]["head"] == before[0], "audit head")
            self.reopen()
        require(before == self.identity(), "read-only operation changed head or state")
        return result

    def apply(self, op, index, fault):
        from tests.support.gen2_legacy_rng import CUP
        from .scenario import READS

        self.phases = {}
        self.request = None
        if op == "create":
            return self._open()
        if op in READS:
            return self._inspect(op)
        rt = self.rt
        before = self.identity()
        if op == "fork":
            self.source_head = tuple(self.store.branch_head(self.run, self.source))
            rt.fork("y-child", "y-fork")
            self.pointer = "y-child"
            self.reopen()
            require(before[2:] == self.identity()[2:], "fork sporting state")
            require(self.rt.header["parent_revision_id"] == before[0], "fork ancestor")
            return self.identity()
        if op == "restore-draw":
            result = rt.restore(self.draw[0], "y-restore")
            require(self.identity()[2:] == self.draw[2:], "restore draw")
            self.match_ids.clear()
            self.saved_matches.clear()
            return result
        action = {
            "schedule": "create-edition",
            "week2": "transition",
            "week3": "transition",
            "publish": "transition",
            "semis": "next-slot",
            "final": "next-slot",
            "confirm": "confirm-result",
        }.get(op, op)
        options = {}
        if op == "schedule":
            options["data"] = self.edition
        if op in ("submit", "approve", "draw", "confirm"):
            options["edition_id"] = CUP
        if op == "submit":
            self.entrants = [
                p.player_id for p in rt.lifecycle[2].players if p.tour_entry_week
            ][:4]
            if len(self.entrants) != 4:
                raise Unsupported("fewer than four eligible entrants")
            options["data"] = {"player_ids": self.entrants}
        # Negative control on a real execution path, confined to B's own input.
        options["seed"] = 232 if fault == "command" and op == "semis" else 231
        name = f"y-{index}"
        # Retain exactly what is handed to the shared command builder. A
        # different input can produce the same scores and accepted logs.
        self.request = {"action": action, "name": name, **options}
        reply = timed_step(rt, action, name, self.phases, **options)
        require(rt.head_id == before[0] and rt.pending, "execute published before Save")
        rid = f"y-save-{index}"
        with measure(self.phases, "save"):
            rt.save(rid)
        require(
            rt.head_id == rid
            and rt.header["parent_revision_id"] == before[0]
            and not rt.pending,
            "save lineage",
        )
        if op == "draw":
            self.draw = self.identity()
        self.steps += 1
        return reply

    def capture(self, op, result):
        rt = self.rt
        require(
            not rt.pending
            and tuple(self.store.branch_head(self.run, self.pointer))
            == (rt.head_id, rt.head_root),
            "SQLite branch pointer",
        )
        if self.source_head:
            require(
                tuple(self.store.branch_head(self.run, self.source))
                == self.source_head,
                "fork changed source",
            )
        if op in ("create", "week2", "week3", "publish"):
            require(
                rt.cp.week.week
                == {"create": 1, "week2": 2, "week3": 3, "publish": 4}[op],
                "week boundary",
            )
        matches = {}
        if op in ("semis", "final"):
            ids = result["match_ids"]
            matches = {mid: rt.match_detail(mid).model_dump(mode="json") for mid in ids}
            require(len(ids) == len(matches), "duplicate match")
            check_round(op, matches, self.entrants, self.finalists)
            self.match_ids.extend(ids)
            self.saved_matches.update(hashes(rt, ids))
            self.slot_count += 1
            self.matches += len(matches)
            self.rallies += sum(
                len(m["result"]["rally_log"]["events"]) for m in matches.values()
            )
            winners = [m["result"]["winner_player_id"] for m in matches.values()]
            if op == "semis":
                self.finalists = winners
            else:
                (self.champion,) = winners
        if op in ("reopen", "restart", "audit", "publish"):
            require(
                self.saved_matches == hashes(rt, self.match_ids), "Saved record drift"
            )
            for mid in self.match_ids:
                check_match(mid, rt.match_detail(mid).model_dump(mode="json"))
        ranking = [r.model_dump(mode="json") for r in rt.state.rankings[-1].rows]
        if op == "publish":
            check_ranking(ranking, self.entrants, self.finalists, self.champion)
        return dict(
            matches=matches,
            match_order=self.match_ids.copy(),
            ranking=ranking,
            owner={"run": self.run, "branch": self.pointer},
            revision=rt.header,
            state=rt.state.model_dump(mode="json"),
            request=self.request,
            receipt=result,
            players=[p.model_dump(mode="json") for p in rt.cp.players],
            checkpoint=rt.cp_fp,
            tour=rt.tour_fingerprint,
            root=rt.head_root,
            record_sha256=self.saved_matches.copy(),
            wire_sha256={
                mid: sha256(rt.match_detail(mid).model_dump_json().encode()).hexdigest()
                for mid in self.match_ids
                if matches or op in ("reopen", "restart", "publish")
            },
        )


def record(folder, case, fault, timing):
    from beta_engine.experiment_gen2 import inspection_budget, match_workers

    with (
        Trace(
            folder / "trace", digest(case), byte_limit=int(os.environ["Y_TRACE_LIMIT"])
        ) as trace,
        closing(Cup(folder / "cup.sqlite", case)) as cup,
    ):
        for index, op in enumerate(case["operations"]):
            if fault == "crash" and index == 0:
                os._exit(73)
            if fault == "timeout" and index == 0:
                time.sleep(120)
            free = inspection_budget._available()
            calls_before = (
                cup.store.serial_encoding_stats.get("calls", 0) if index else 0
            )
            collections = [gen["collections"] for gen in gc.get_stats()]
            before = overlap.snapshot(match_workers._WORKERS)
            start, cpu = time.perf_counter(), time.process_time()
            reply = cup.apply(op, index, fault)
            if fault == "reread" and op == "week2":
                # Real redundant verified reopens in the lab only, never a sleep.
                for _ in range(6):
                    cup.reopen()
            elapsed, used = time.perf_counter() - start, time.process_time() - cpu
            workers_cpu_s = overlap.delta(
                before, overlap.snapshot(match_workers._WORKERS)
            )
            calls_after = cup.store.serial_encoding_stats.get("calls", 0)
            gc_delta = [
                gen["collections"] - old
                for gen, old in zip(gc.get_stats(), collections, strict=True)
            ]
            start_capture, capture_cpu = time.perf_counter(), time.process_time()
            payload = cup.capture(op, reply)
            alter(payload, fault, op)
            pos = trace.file.tell()
            trace.add(op, payload)
            sample = dict(
                index=index,
                operation=op,
                wall_s=elapsed,
                cpu_s=used,
                capture_s=time.perf_counter() - start_capture,
                capture_cpu_s=time.process_time() - capture_cpu,
                phases=cup.phases,
                gc_collections=gc_delta,
                free_before_mib=free // (1 << 20) if free is not None else None,
                workers_cpu_s=workers_cpu_s,
                worker_matches=getattr(match_workers._WORKERS, "played", 0),
                worker_children=len(getattr(match_workers._WORKERS, "children", ())),
                workers_ready=sum(
                    child.ready
                    for child in getattr(match_workers._WORKERS, "children", ())
                ),
                writer_calls=calls_after - calls_before if cup.phases else 0,
                db_bytes=cup.path.stat().st_size,
                observation_bytes=trace.file.tell() - pos,
                head=cup.rt.head_root,
                checkpoint=cup.rt.cp_fp,
                matches=cup.matches,
                rallies=cup.rallies,
                slots=cup.slot_count,
            )
            timing.write(encode(sample) + b"\n")
            timing.flush()
        require(
            cup.store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
            "SQLite integrity",
        )
        require(
            not cup.store.db.execute("PRAGMA foreign_key_check").fetchall(),
            "foreign keys",
        )
    if fault == "incomplete":
        with (folder / "trace").open("rb+") as output:
            output.truncate(output.seek(0, 2) - 30)


def main():
    folder = Path.cwd()
    root = Path(os.environ["Y_ENGINE"]).resolve()
    os.chdir(root)
    from beta_engine.experiment_gen2 import internal

    require(
        Path(internal.__file__).resolve().is_relative_to(root / "src"), "foreign engine"
    )
    build = json.loads(os.environ["Y_SELECTION"])
    op = sys.argv[1]
    if op in {"restart", "audit"}:
        build.update(profile="off", disable=None, native=False, engine="python")
        os.environ["SQUASH_GEN2_NATIVE"] = "0"
    proof = build["artifact"]["files"] if build["native"] else None
    imported = activate(root, proof)
    internal.configure_internal_runtime()
    effective = verify_profile(build)
    if op not in {"restart", "audit"}:
        (folder / "activation.json").write_bytes(
            encode(
                dict(
                    selection=digest(build),
                    imported_sha256=imported,
                    effective=effective,
                )
            )
            + b"\n"
        )
    from tests.support import gen2_legacy_rng as helpers_check

    require(
        Path(helpers_check.__file__).resolve().is_relative_to(root / "tests"),
        "foreign fixtures",
    )
    if op in {"restart", "audit"}:
        run, source, pointer, ids, steps = json.loads(sys.argv[2])
        path = folder / "cup.sqlite"
        result = (
            cold(path, (run, source, pointer, ids))
            if op == "restart"
            else helpers_check.audit(path, run, pointer, steps)
        )
        if "beta_engine.experiment_gen2._g2_canonical" in sys.modules:
            raise NativeUnavailable("cold check imported an extension")
        print(json.dumps(result))
        return
    case = json.loads((folder / "case.json").read_bytes())
    require(valid(case), "invalid case")
    with (folder / "samples").open("xb") as timing:
        record(folder, case, op, timing)
    if proof is None and "beta_engine.experiment_gen2._g2_canonical" in sys.modules:
        raise NativeUnavailable("Python leg imported an extension")


if __name__ == "__main__":
    try:
        main()
    except NativeUnavailable as exc:
        print("NATIVE UNAVAILABLE", str(exc))
        sys.exit(7)
    except TraceLimit as exc:
        print("TRACE LIMIT", str(exc))
        sys.exit(6)
    except (Unsupported, NotImplementedError) as exc:
        print(str(exc))
        sys.exit(4)
    except AssertionError as exc:
        print("ORACLE", str(exc))
        sys.exit(3)
