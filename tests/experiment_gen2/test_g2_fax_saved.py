"""EXPERIMENT — DO NOT MERGE. Real commands, independent processes, disposable stores."""

import hashlib
import json
import os
import platform
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.pr_critical
def test_fax_is_local_to_opted_in_calendar_and_sporting_owner(monkeypatch):
    from beta_engine.experiment_gen2.fax_entry import load

    rt = SimpleNamespace(payload={"content": {}}, k27_enabled=True, pointer_id="fork", branch_id="owner")
    monkeypatch.setenv("G2_FAX_V4", "1")
    assert load(rt) is None
    rt.payload["content"]["run_package_state"] = {
        "state": {"package_versions": [{"provenance": {"adapter": "experiment.gen2.fax-w13.v1"}}]}
    }
    with pytest.raises(ValueError, match="owned L5 root"):
        load(rt)
    rt.pointer_id = rt.branch_id
    monkeypatch.delenv("G2_FAX_V4")
    with pytest.raises(ValueError, match="G2_FAX_V4"):
        load(rt)


@pytest.mark.pr_critical
def test_calendar_copy_has_only_original_dates_and_no_draw(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from experiment_gen2_fax_seed import document

    doc = document(True)
    marked = {
        e.source_entity_id: e.payload
        for e in doc.entities
        if "native_announcement_week" in e.payload.get("event_level_overrides", {})
    }
    assert sorted(marked) == doc.provenance["selected"]
    assert len(marked) == 4
    for event in marked.values():
        week = event["event_level_overrides"]["native_announcement_week"]["week"]
        assert week == event["season_week"] - 8
        assert not {"draw", "draw_input", "applications", "ranking_snapshot"} & set(event)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(folder, name, program, *args, workers=False, w21=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("G2_")}
    env.update(
        PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))),
        PYTHONHASHSEED="0",
        G2_L5="1",
        G2_SHARE="1",
        G2_INCR="1",
        G2_K27="1",
        G2_FAX_V4="1",
        BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2",
        BETA_ENGINE_MATCH_WORKERS="0",
    )
    if w21:
        env["G2_FAX_W21"] = "1"
        if os.getenv("G2_FAX_OPEN") == "1":
            env["G2_FAX_OPEN"] = "1"
            if os.getenv("G2_FAX_SHARED") == "1":
                env["G2_FAX_SHARED"] = "1"
            if os.getenv("G2_FAX_NATIVE") == "1":
                env["G2_FAX_NATIVE"] = "1"
    if workers:
        env.update(
            G2_PARALLEL="4",
            G2_PARALLEL_TRANSFER="json",
            G2_PARALLEL_INPUT="compact",
            G2_SLOT_RANKING="1",
            G2_PARALLEL_CHECK="1",
        )
    path = folder / (name + ".log")
    cmd = [sys.executable, f"scripts/experiment_gen2_{program}.py", *map(str, args)]
    start = time.perf_counter()
    with (
        path.open("x") as out,
        subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT) as proc,
    ):
        _, status, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
    sample = {
        "phase": name,
        "exit": proc.returncode,
        "wall": round(time.perf_counter() - start, 6),
        "user": usage.ru_utime,
        "system": usage.ru_stime,
        "maxrss_kib": usage.ru_maxrss,
        "workers": 4 if workers else 0,
        "bytes": (folder / "l5.sqlite").stat().st_size if (folder / "l5.sqlite").is_file() else None,
    }
    with (folder / "processes.jsonl").open("a") as out:
        print(json.dumps(sample, sort_keys=True), file=out)
    print(sample, flush=True)
    assert proc.returncode == 0, path.read_text()[-4000:]
    return path.read_text().strip().splitlines()


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver needs Linux /proc and wait4")
def test_saved_draw_after_migration(tmp_path):
    pair = os.getenv("FAX_V4_PAIR") == "1"
    folder = Path(os.environ.get("FAX_V4_EVIDENCE", tmp_path / "fax")).resolve()
    run_to_w14(folder, pair)


def run_to_w14(folder, pair):
    population = 1040 if pair else 144
    folder.mkdir(exist_ok=False)
    ref, l2, db = (folder / f"{label}.sqlite" for label in ("seed", "l2", "l5"))
    seed = json.loads(
        run(folder, "seed", "fax_seed", ref, "--population", population, *(["--pair"] if pair else []))[-1]
    )
    run(
        folder,
        "extract",
        "season",
        "l2-replay",
        ref,
        l2,
        "--start-seq",
        "1000",
        "--compress",
        "--log",
        folder / "l2.jsonl",
    )
    migration = json.loads(run(folder, "migration", "season", "l5-migrate", l2, db)[-1])
    assert migration["revision_id"] == seed["revision"]
    identity = {
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "seed": seed,
        "migration": migration,
        "sha256": {p.name: sha(p) for p in (ref, l2, db)},
    }
    (folder / "fixture.json").write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n")
    root, reports = migration["root"], {}
    for phase in ("prepare", "draw", "reject", "adopt", "recover", "partial", "play", "publish", "audit"):
        before = sha(db)
        lines = run(
            folder,
            phase,
            "fax_saved",
            phase,
            db,
            "--steps",
            folder / (phase + ".jsonl"),
            workers=phase in {"prepare", "draw", "partial", "play"},
        )
        row = reports[phase] = json.loads(lines[-1])
        assert row["phase"] == phase and row["start"] == root
        if phase in ("audit", "reject"):
            assert before == sha(db) and row["end"] == root
        root = row["end"]
    assert reports["prepare"]["population"] == population
    assert reports["prepare"]["parallel_checked"] == 118
    assert reports["draw"]["parallel_checked"] == 20
    assert reports["prepare"]["w7"] == reports["draw"]["w7"] != reports["draw"]["w8"]
    assert (
        reports["draw"]["revision"]
        == reports["adopt"]["draw_revision"]
        == reports["recover"]["draw_revision"]
    )
    assert reports["adopt"]["pending"] == len(reports["draw"]["draws"]) == (2 if pair else 1)
    assert {
        "missing-draw",
        "damaged-draw",
        "missing-w7",
        "wrong-source",
        "changed-applicant",
        "changed-wc",
        "expected_saved_head",
        "mixed-ranking",
        "foreign-run",
        "foreign-branch",
        "withdrawn-notice",
        "ambiguous-confirmation",
    } <= reports["reject"]["rejected"].keys()
    play, published, audit = (reports[name] for name in ("play", "publish", "audit"))
    assert reports["partial"]["log"] == play["log"] == audit["archived"]
    assert play["played"] == published["played"]
    assert sum(row["matches"] for row in play["played"].values()) == (86 if pair else 35)
    assert reports["partial"]["parallel_checked"] == 0
    assert play["parallel_checked"] == (85 if pair else 33)
    assert len(reports["draw"]["rejected"]) == 4 and len(reports["reject"]["rejected"]) == 26
    for eid, source in reports["draw"]["draws"].items():
        facts = audit["decisions"][eid]
        assert facts["schema"] == "calendar_tournament_edition.v4"
        assert facts["source_root"] == reports["draw"]["end"]
        assert facts["draw"] == source["draw"]
        assert facts["ranking"] == reports["prepare"]["w7"]
        assert (source["main"], len(source["wc"]), source["q"]) == (
            (18, 2, 16) if eid.endswith("017") else (26, 2, 24)
        )
    assert audit["sqlite"] == "ok" and audit["checkpoint"]["fingerprint"] == published["cp"]
    assert audit["replay"]["started_at"] == migration["revision_id"]
    assert audit["replay"]["head"] == published["revision"]
    assert audit["effect"]["points"] == {eid: item["points"] for eid, item in play["played"].items()}
    assert audit["effect"]["published"] == published["w14"] != audit["effect"]["control"]
    assert all(v["entered"] for v in audit["effect"]["changes"].values())
    (folder / "reports.json").write_text(json.dumps(reports, indent=2, sort_keys=True) + "\n")
