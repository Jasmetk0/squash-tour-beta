"""Synthetic L5 careers. Reuse 4297c6753's gen2_case and window_case scenarios.

Run as an isolated process with PYTHONPATH=src;. and no external career input.
Gen II HTTP Save and Restore allocate UUIDs. Use the same L5 operations with
explicit fixture revision IDs, so the complete signed histories reproduce.
"""

from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys


@dataclass(frozen=True)
class Corpus:
    path: Path
    run: str
    branch: str
    head: tuple[str, str]
    views: list[dict]
    report: dict


def _check(valid, message):
    if not valid:
        raise ValueError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _digest(obj):
    # For comparisons of projections only. Original L5 bytes come from the store.
    return _sha(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def _step(rt, action, name, *, seed=231, data=None, edition_id=None):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    cmd = CalendarTourCommand(
        action=action, command_id=name, edition_id=edition_id,
        expected_saved_head=rt.head_id, expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint, seed=seed, data=data or {},
        operator_label="Admin", audit_reason="Synthetic physical storage fixture",
    )
    preview = rt.preview_payload(cmd)
    return rt.execute({
        "command": cmd.model_dump(mode="json"),
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })


def _inspection(rt):
    from beta_engine.application.calendar_tour_service import CalendarTourService

    rt._check_head()
    with rt._step_scope(), rt._patches({}):
        return CalendarTourService(None)._inspection_from_context(
            rt.mirror.session, rt.run_id, rt.branch_id, rt._ctx(), rt.state,
            rt.signed, {id(rt.cp): (rt.cp, rt.cp_fp)},
        )


@contextmanager
def _opened(career, pointer):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(str(career.database), run_id=career.run)) as store:
        with closing(L5Runtime.open(store, career.run, career.source, pointer=pointer)) as rt:
            _check(not rt.pending and not rt.recovery, "unexpected recovered draft")
            yield rt


def _play(case, career):
    with _opened(career, career.source) as rt:
        _step(rt, "transition", "advance-0-1")
        rt.save("x-week-2")
        fields = case.review_fields(_inspection(rt))
        for eid, entrants in fields.items():
            _step(rt, "create-edition", f"approve-{eid}", data=case.intent(eid, entrants))
            rt.save(f"x-approved-{eid}")
        for week in (3, 4):
            _step(rt, "transition", f"advance-0-{week - 1}")
            rt.save(f"x-week-{week}")
        _slots(rt, 1, 2)
        rt.save("x-qualification")
    with _opened(career, career.source) as rt:
        _slots(rt, 3, 6)
        rt.save("x-main")
        for i, eid in enumerate(case.edition_ids):
            _step(rt, "confirm-result", f"confirm-{eid}", edition_id=eid)
            rt.save(f"x-confirm-{i}")
        _step(rt, "transition", "advance-0-4")
        rt.save("x-published")
        _check(rt.state.week.week == 5, "expected publication week")
        awards = {(row.player_id, award.edition_id) for row in rt.state.rankings[-1].rows
                  for award in row.counted_results}
        _check(awards == {(p, eid) for eid, group in fields.items() for p in group}, "ranking coverage")
        rt.fork("x-child", "x-inherited")
    with _opened(career, "x-child") as rt:
        rt.restore("x-qualification", "x-restored")
    with _opened(career, "x-child") as rt:
        _step(rt, "next-slot", "fork-main-slot-3", seed=772)
        rt.save("x-fork-play")
        rt.fork("x-nested", "x-nested-inherited")
    with _opened(career, "x-nested") as rt:
        # A new command seed at slot 3 does not reseed frozen matches. To
        # obtain another actual future, change a reviewed sporting input
        # before either field is approved. Use exactly the same active players.
        rt.restore("x-week-2", "x-nested-restore")
        _check(case.review_fields(_inspection(rt)) == fields, "restored field differs")
        for eid, other in zip(case.edition_ids, reversed(case.edition_ids), strict=True):
            _step(rt, "create-edition", f"alternate-{eid}", data=case.intent(eid, fields[other]))
            rt.save(f"x-alternate-approved-{eid}")
        for week in (3, 4):
            _step(rt, "transition", f"alternate-open-{week}")
            rt.save(f"x-alternate-week-{week}")
        _step(rt, "next-slot", "alternate-first-slot")
        rt.save("x-nested-alternate")


def _slots(rt, first, last):
    for number in range(first, last + 1):
        reply = _step(rt, "next-slot", f"padded-pair-slot-{number}")
        _check(reply["slot"] == number and not reply["remaining"], "partial slot")
        _check(len(reply["match_ids"]) == (8, 8, 10, 8, 4, 2)[number - 1], "match count")


def _main(scenario, career):
    """W61/O37 uses the supported standalone synthetic Main (pair is W52 only)."""
    from tests.support.gen2_native_qmain import published_professionals

    main = scenario.main
    entity, = main.document(scenario.calendar)["entities"]
    with _opened(career, career.source) as rt:
        _step(rt, "create-edition", "schedule-main", data=entity["payload"])
        rt.save("x-scheduled")
        for week in (2, 3):
            _step(rt, "transition", f"open-w{week}")
            rt.save(f"x-week-{week}")
        entrants = sorted(published_professionals(_inspection(rt)))[:main.size]
        _check(len(entrants) == main.size, "insufficient published professionals")
        _step(rt, "submit", "submit-main", edition_id=main.edition_id, data={"player_ids": entrants})
        _step(rt, "approve", "approve-main", edition_id=main.edition_id)
        _step(rt, "draw", "draw-main", edition_id=main.edition_id)
        rt.save("x-draw")
        for slot, count in enumerate((4, 2, 1), 1):
            reply = _step(rt, "next-slot", f"round-{slot}")
            _check(len(reply["match_ids"]) == count, "Main round coverage")
            rt.save(f"x-round-{slot}")
        _step(rt, "confirm-result", "confirm-main", edition_id=main.edition_id)
        rt.save("x-confirm-0")
    with _opened(career, career.source) as rt:
        _step(rt, "transition", "publish-main")
        rt.save("x-published")


def _heads(db):
    return {branch: (rid, root) for branch, rid, root in db.execute(
        "SELECT branch_id, head_revision_id, head_root FROM l5_branches ORDER BY branch_id"
    )}


def _closed(path):
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(str(path) + suffix)
        _check(not sidecar.exists() and not sidecar.is_symlink(), "unexpected database sidecar")


def _freeze(career, path):
    with closing(career.sqlite()) as src, closing(sqlite3.connect(path)) as dst:
        src.execute("BEGIN")
        heads = _heads(src)
        _check(heads[career.source][0] == "x-published", "unexpected saved revision")
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
        _check(heads == _heads(dst), "backup changed branch HEAD")
    _closed(path)
    return heads


def _match_detail(match):
    result = match.result
    _check(result.rally_log and result.rally_log.events and result.timeline_log
           and result.stamina_log, "missing detail")
    return _sha(match.model_dump_json().encode())


def _scan(rt):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import history_lookup as h, runtime_l5 as l5

    @l5._sport_scope
    def read(runtime):
        rows = []

        def accept(key, event, origin):
            if not isinstance(event, GlobalSlot):
                return
            h.owned(runtime, event)
            schedule = {m.match_id: m.edition_id for m in event.scheduled}
            _check(len(schedule) == len(event.scheduled), "duplicate scheduled ID")
            for item in event.accepted:
                h.owned(runtime, item)
                _check(item.week == event.week, "wrong slot time")
                result = item.result
                rows.append(dict(
                    mid=item.match_id, slot=event.number, edition=schedule[item.match_id],
                    digest=key, detail=_match_detail(item), origin=origin,
                    players=[result.player_a_id, result.player_b_id],
                    time=[item.week.season_index, item.week.week],
                    status=result.termination_reason.value, rallies=len(result.rally_log.events),
                ))

        for key in runtime.closed["cp.events"].element_digests(runtime.store):
            raw = runtime.store.get_utf8_bytes(key)
            with h._own_memos():
                accept(key, h.decode_checkpoint_event(raw, l5._event_model), "closed")
        window = runtime.windows["cp.events"]
        for key, event in zip(window.digests, runtime.cp.events, strict=True):
            accept(key, event, "live")

        ids = [row["mid"] for row in rows]
        pos = (runtime.head_id, runtime.head_root)
        if ids:
            batch = runtime.match_details(ids, saved_revision=pos)
            for match, row in zip(batch, rows, strict=True):
                _check(match.match_id == row["mid"] and _match_detail(match) == row["detail"],
                       "Saved batch differs from full scan")
        return {
            "label": runtime.head_id, "revision": runtime.head_id, "root": runtime.head_root,
            "run": runtime.run_id, "branch": runtime.pointer_id, "owner": runtime.branch_id,
            "week": [runtime.cp.week.season_index, runtime.cp.week.week], "matches": rows,
            "ranking": _sha(runtime.state.rankings[-1].model_dump_json().encode()),
        }

    return read(rt)


def _inspect(path, run, heads, *, full=True):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, historical_reader

    _closed(path)
    before = _file_sha(path)
    st = path.stat()
    identity = st.st_dev, st.st_ino
    views, revisions = [], {}
    with closing(L5Store.inspection_reader(str(path), run, identity, immutable=True)) as store:
        db = store.db
        db.execute("PRAGMA query_only=ON")
        _check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity_check")
        _check(not db.execute("PRAGMA foreign_key_check").fetchall(), "foreign_key_check")
        _check(not db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone(), "unexpected draft")
        _check(_heads(db) == heads, "changed HEAD")
        for pointer, head in heads.items():
            chain = store.authenticated_lineage(run, pointer, expected_head=head)
            owner = chain[0][2]["sporting_branch_id"]
            with closing(L5Runtime.open(store, run, owner, pointer=pointer, recover=False)) as rt:
                _check((rt.head_id, rt.head_root) == head, "detached HEAD")
                for rid, root, header in reversed(chain):
                    if header["branch_id"] != pointer:
                        continue
                    revisions[rid] = root
                    audit_checkpoint(store, run, rid, root)
                    if (rid, root) == head:
                        views.append(_scan(rt))
                    elif full and rid in {"x-week-4", "x-qualification", "x-main", "x-confirm-0",
                                          "x-confirm-1", "x-inherited", "x-restored", "x-draw",
                                          "x-round-1", "x-round-2", "x-round-3",
                                          "x-nested-inherited", "x-nested-restore"}:
                        with historical_reader(rt, owner, pointer, (rid, root), semantic=True) as old:
                            _check((old.head_id, old.head_root) == (rid, root), "detached historical view")
                            views.append(_scan(old))
        _check(dict(db.execute("SELECT revision_id, root FROM l5_revisions")) == revisions,
               "unreachable revision")
        store.assert_same_file()
    _closed(path)
    _check(_file_sha(path) == before, "source copy changed")
    return views, revisions


def generate(directory: Path, weeks: int = 52) -> Corpus:
    """Create only fresh, local files below the caller's disposable directory."""
    if not __debug__:
        raise RuntimeError("Gen II creation and Replay helpers require assertions")
    if type(weeks) is not int or weeks not in (52, 61):
        raise ValueError("supported synthetic calendars are W52 and W61")
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from tests.support.gen2_native import NativeScenario, RankedMain
    from tests.support.gen2_native_qmain import PaddedPairCase

    work = Path(directory).resolve() / f"synthetic-{weeks}"
    work.mkdir(parents=True, exist_ok=False)
    if weeks == 52:
        case = PaddedPairCase("synthetic-batch-history", population=128, play_week=4)
        career = case.create(work)
        _play(case, career)
        profile = "PaddedPairCase"
        scenario = case.scenario
        edition_seeds = [entity["payload"]["seed"] for entity in case.category()["entities"]]
        last = "x-nested"
    else:
        scenario = NativeScenario(main=RankedMain(size=8), population=24, width=61, offset=37)
        career = scenario.create(work / "career.sqlite")
        _main(scenario, career)
        profile = "RankedMain"
        edition_seeds = [scenario.main.seed]
        last = career.source

    # Fork at published HEAD, then nested fork at child HEAD. This one chain
    # covers *every* revision, including the abandoned future before Restore.
    audit = career.audit(branch=last)
    path = work / "frozen.sqlite"
    heads = _freeze(career, path)
    views, revisions = _inspect(path, career.run, heads)
    _check((audit["head"], audit["revisions"] + 1) == (heads[last][0], len(revisions)),
           "incomplete root Replay")
    published = next(v for v in views if v["revision"] == "x-published")
    _check(len(published["matches"]) == (40 if weeks == 52 else 7), "incomplete published results")
    report = {
        "profile": profile, "synthetic": True, "calendar": scenario.calendar,
        "population": scenario.population, "seed": scenario.seed,
        "edition_seeds": edition_seeds, "command_seed": 231,
        "seed_overrides": {"fork-main-slot-3": 772} if weeks == 52 else {},
        "weekly_rng": career.opening["command"]["weekly_rng"], "replay": audit,
        "roots": revisions, "views_sha256": _digest(views),
        "matches": len(published["matches"]), "ranking_sha256": published["ranking"],
        "rallies": sum(m["rallies"] for m in published["matches"]),
        "status": sorted({m["status"] for m in published["matches"]}),
    }
    return Corpus(path, career.run, career.source, heads[career.source], views, report)


def prove_copy(corpus: Corpus, path: Path) -> dict:
    """Validate a private, closed rematerialization and continue it in a new interpreter."""
    path = Path(path).resolve(strict=True)
    _check(not path.samefile(corpus.path), "refusing to continue source")
    before = _file_sha(corpus.path)
    heads = {v["branch"]: (v["revision"], v["root"]) for v in corpus.views}
    views, roots = _inspect(path, corpus.run, heads, full=False)
    _check(roots == corpus.report["roots"], "materialized revision set changed")
    _check(views == [v for v in corpus.views if heads[v["branch"]][0] == v["revision"]],
           "materialized details differ")
    # Reopen separately and replay the longest chain (including Restore and
    # every nested fork) before advancing the source pointer on this copy.
    nested = {}
    if "x-nested" in heads:
        from tests.support.gen2_http import run_cli

        result = run_cli("audit", path, "--run", corpus.run, "--branch", "x-nested")
        _check(result == corpus.report["replay"], "materialized nested Replay differs")
        nested["nested_replay"] = result
    child = subprocess.run(
        [sys.executable, "-m", "tests.support.gen2_portable_continuation",
         str(path), corpus.run, corpus.branch, "x-continued"],
        check=True, stdout=subprocess.PIPE, text=True,
    )
    result = json.loads(child.stdout)
    _check(result["pre_audit"]["head"] == corpus.head[0], "wrong starting HEAD")
    _check(result["after_week"]["week"] == result["before_week"]["week"] + 1, "failed to advance")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        _check(_heads(db) == {**heads, corpus.branch: ("x-continued", result["saved_root"])},
               "continuation changed unrelated branch")
    _check(_file_sha(corpus.path) == before, "source changed during continuation")
    return nested | {key: result[key] for key in ("pre_audit", "post_audit", "saved_root", "cp_audit_events")}
