"""Synthetic Y2 reports and sidecars only. No compiler, worker or engine."""

import json

import pytest

from experiments.phase2_y_differential import evidence
from experiments.phase2_y_differential.build import BASE, DISABLE, LAB
from experiments.phase2_y_differential.compare import digest, encode
from experiments.phase2_y_differential.scenario import CHAIN

ABI = ".cp312-win_amd64.pyd"
BIN = "b" * 64
SOURCE = "c" * 64


def selection(engine, profile):
    build = dict(
        engine=engine,
        native=engine != "python",
        profile=profile,
        disable=None,
        sha=BASE,
        tree="a" * 40,
        python_hash_seed=0,
        slot_workers=1,
    )
    if build["native"]:
        phases = ["version"] if engine == "zig" else []
        record = dict(sha256=BIN, sources=SOURCE, module="_g2_canonical" + ABI)
        artifact = dict(
            compiler=engine,
            abi=ABI,
            builder_sha256=digest("builder"),
            compiler_sha256=digest(engine),
            source_sha256=SOURCE,
            files=dict(record=record, sha256=BIN, abi=ABI, target=digest("target")),
            checks=[
                dict(phase=p, reason="exit", exit_code=0)
                for p in [*phases, "build", "--check"]
            ],
        )
        if engine == "zig":
            artifact.update(adapter_sha256=digest("adapter"), version="0.15.2")
        artifact["fingerprint"] = digest([BASE, build["tree"], artifact])
        build["artifact"] = artifact
    return build


def leg(build, case):
    switches = {}
    if build["profile"] == "fast":
        switches = {"SQUASH_GEN2_" + k: "1" for k in DISABLE}
        switches["SQUASH_GEN2_CPP_CANONICAL"] = "on"
    samples = []
    for i, op in enumerate(case["operations"]):
        phases = {}
        if op in CHAIN[1:]:
            phases = {
                k: dict(wall_s=0.005, cpu_s=0.0)
                for k in ("command", "preview", "payload", "execute", "save")
            }
        samples.append(
            dict(
                operation=op,
                index=i,
                phases=phases,
                wall_s=0.075,
                cpu_s=0.03125,
                capture_s=0.02,
                capture_cpu_s=0,
                writer_calls=int(
                    bool(switches and build["native"] and op in ("semis", "final"))
                ),
                free_before_mib=9000 - i,
                worker_matches=3,
                worker_children=2,
                workers_cpu_s=0.25,
                workers_ready=1,
                matches=3,
                rallies=42,
                slots=2,
                observation_bytes=400,
                db_bytes=128,
            )
        )
    return dict(
        status="PASS",
        reason="exit",
        exit_code=0,
        samples=samples,
        trace_sha256=digest("trace"),
        trace_bytes=10000,
        activation=dict(
            selection=digest(build),
            effective=switches,
            imported_sha256=BIN if build["native"] else None,
        ),
        metrics=dict(
            wall_s=2.3,
            tree_cpu_s=1.5,
            tree_peak_rss_bytes=900,
            tree_peak_commit_bytes=500,
            processes_total=4,
            processes_peak=3,
        ),
        excerpt="PRIVATE_DATA /sensitive/path",
    )


def fixture(engine="zig", profile="fast", scenario="medium"):
    case = json.loads((LAB / "corpus" / (scenario + ".json")).read_bytes())
    env = dict(
        lab_commit="e" * 40,
        lab_code=digest("code"),
        abi=ABI,
        logical_cpus=8,
        python="3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]",
        platform="Windows-10-10.0.19045-SP0",
        compiler="MSC v.1943 64 bit (AMD64)",
        sqlite="3.49.1",
        dependencies={
            k: "1.2.3"
            for k in (
                "pydantic",
                "pydantic-core",
                "sqlalchemy",
                "fastapi",
                "pytest",
                "httpx",
            )
        },
        extra="/PRIVATE_DATA/path",
    )
    ctx = dict(
        schema="Y.2",
        environment=env,
        fault="none",
        limits=dict(timeout=60, disk_limit=256 << 20),
        A=selection("python", "off"),
        B=selection(engine, profile),
    )
    pairs = [
        dict(
            status="PASS",
            first=None,
            order=order,
            case_sha256=digest(case),
            compared=len(case["operations"]),
            differing_frames=0,
            runs={k: leg(ctx[k], case) for k in "AB"},
        )
        for order in ("AB", "BA")
    ]
    return dict(
        command=[
            "python",
            "-B",
            "-m",
            "experiments.phase2_y_differential",
            scenario,
            "--b",
            profile,
            "--b-engine",
            engine,
            "--pairs",
            "2",
        ],
        status="PASS",
        context=ctx,
        case=case,
        case_sha256=digest(case),
        pairs=pairs,
        expected_pairs=2,
        reused=[],
    )


def write(folder, report):
    folder.mkdir(exist_ok=True)
    key = digest([report["context"], report["case"], False, False])
    report["experiment"] = key
    for i, pair in enumerate(report["pairs"]):
        (folder / f"pair-{i}.json").write_bytes(
            encode(dict(pair=pair, seal=digest([key, pair])))
        )
    path = folder / "report.json"
    path.write_bytes(encode(report))
    return path


def test_compact_legs_no_logs_or_local_paths(tmp_path, capsys):
    paths = [
        write(tmp_path / e, fixture(e, p))
        for e, p in [("msvc", "off"), ("zig", "fast"), ("python", "fast")]
    ]
    assert evidence.main(paths) == 0
    output = capsys.readouterr().out
    assert "PRIVATE_DATA" not in output and str(tmp_path) not in output
    data = json.loads(output)
    assert data == evidence.manifest(paths)
    assert data["trace_sha256"] == digest("trace")
    native_off, native_fast, python = data["series"]
    assert native_off["pairs"][1]["B"]["final"][0]["writer_calls"] == 0
    assert native_fast["builds"]["B"]["artifact"]["compiler_sha256"] == digest("zig")
    assert native_fast["builds"]["B"]["artifact"]["binary_sha256"] == BIN
    assert "artifact" not in python["builds"]["B"]
    assert [pair["order"] for pair in native_fast["pairs"]] == ["AB", "BA"]
    measured = native_fast["pairs"][0]["B"]
    assert measured["wall_ms"] == 2300 and measured["tree_cpu_ms"] == 1500
    assert measured["final"] == [
        dict(
            index=8,
            writer_calls=1,
            worker_children=2,
            workers_ready=1,
            worker_matches=3,
            free_before_mib=8992,
            workers_cpu_ms=250,
            total_ms=[75, 31.25],
            capture_ms=[20, 0],
            execute_ms=[5, 0],
            preview_ms=[5, 0],
            save_ms=[5, 0],
        )
    ]


def test_positions_preserve_second_final_and_unavailable_readiness(tmp_path):
    report = fixture(scenario="replay")
    del report["pairs"][0]["runs"]["A"]["samples"][10]["workers_ready"]
    data = evidence.manifest([write(tmp_path, report)])
    final = data["series"][0]["pairs"][0]["A"]["final"]
    assert [op["index"] for op in final] == [10, 14]
    assert final[0]["workers_ready"] is None


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(status="NOT RUN"),
        lambda r: r.update(reused=[0]),
        lambda r: r["context"].update(fault="reread"),
        lambda r: r["command"].append("--shrink=12"),
        lambda r: r["command"].append("--resume"),
        lambda r: r["command"].append("--diff-bench"),
        lambda r: r["command"].append("--help"),
        lambda r: r["command"].append("--name=C:/PRIVATE_DATA"),
        lambda r: r["context"]["environment"].update(platform="/PRIVATE_DATA"),
        lambda r: r["context"]["B"].update(native=False),
        lambda r: r["context"]["B"]["artifact"].pop("fingerprint"),
        lambda r: r["case"].update(seed=999),
        lambda r: r["pairs"].pop(),
        lambda r: r["pairs"][1].update(order="AB"),
        lambda r: r["pairs"][1].update(compared=1),
        lambda r: r["pairs"][1].update(differing_frames=1),
        lambda r: r["pairs"][1]["runs"]["B"].update(trace_sha256=digest("drift")),
        lambda r: r["pairs"][1]["runs"]["B"].update(reason="timeout"),
        lambda r: r["pairs"][1]["runs"]["B"].pop("activation"),
        lambda r: r["pairs"][1]["runs"]["B"]["activation"].update(imported_sha256=None),
        lambda r: r["pairs"][1]["runs"]["B"]["activation"].update(effective={}),
        lambda r: r["pairs"][1]["runs"]["B"]["samples"][7].update(writer_calls=0),
        lambda r: r["pairs"][1]["runs"]["B"]["samples"][8].update(writer_calls=0),
        lambda r: r["pairs"][1]["runs"]["A"]["samples"][8].update(writer_calls=1),
        lambda r: r["pairs"][1]["runs"]["A"]["samples"][8].update(
            worker_children=False
        ),
        lambda r: r["pairs"][1]["runs"]["B"]["samples"][8]["phases"].pop("save"),
    ],
)
def test_resealed_but_invalid_report_fails_without_partial_output(
    tmp_path, capsys, change
):
    good = write(tmp_path / "good", fixture("python"))
    report = fixture()
    change(report)
    bad = write(tmp_path / "bad", report)
    assert evidence.main([good, bad]) != 0
    streams = capsys.readouterr()
    assert not streams.out and "PRIVATE_DATA" not in streams.err


@pytest.mark.parametrize(
    "change",
    [
        lambda a: a["checks"].pop(),
        lambda a: a["checks"][0].update(exit_code=1),
        lambda a: a["files"]["record"].update(sha256=digest("other")),
        lambda a: a.update(compiler_sha256=""),
        lambda a: a["files"].update(abi=".other"),
        lambda a: a.update(source_sha256=digest("other")),
    ],
)
def test_recomputed_fingerprint_does_not_replace_native_checks(tmp_path, change):
    report = fixture()
    build = report["context"]["B"]
    artifact = build["artifact"]
    del artifact["fingerprint"]
    change(artifact)
    artifact["fingerprint"] = digest([BASE, build["tree"], artifact])
    for pair in report["pairs"]:
        pair["runs"]["B"]["activation"]["selection"] = digest(build)
    assert evidence.main([write(tmp_path, report)]) != 0


def test_reject_cross_report_case_trace_and_duplicate(tmp_path):
    baseline = write(tmp_path / "clean", fixture())
    drift = fixture("python")
    for pair in drift["pairs"]:
        for run in pair["runs"].values():
            run["trace_sha256"] = digest("other")
    for path in (
        baseline,
        write(tmp_path / "drift", drift),
        write(tmp_path / "case", fixture(scenario="replay")),
    ):
        assert evidence.main([baseline, path]) != 0


@pytest.mark.parametrize(
    "what", ["context", "seal", "sidecar", "embedded", "duplicate_key", "extra"]
)
def test_verify_every_sidecar_and_experiment(tmp_path, what):
    raw = fixture()
    path = write(tmp_path, raw)
    pair = tmp_path / "pair-1.json"
    if what == "context":
        raw["context"]["environment"]["lab_code"] = digest("different")
        path.write_bytes(encode(raw))
    elif what == "embedded":
        raw["pairs"][1]["runs"]["A"]["metrics"]["wall_s"] = 0.1
        path.write_bytes(encode(raw))
    elif what == "extra":
        (tmp_path / "pair-2.json").write_bytes(pair.read_bytes())
    elif what == "duplicate_key":
        path.write_bytes(b'{"status":"PASS",' + path.read_bytes()[1:])
    else:
        record = json.loads(pair.read_bytes())
        if what == "seal":
            record["seal"] = digest("replacement")
        else:
            record["pair"]["runs"]["B"]["metrics"]["wall_s"] = 0.1
        pair.write_bytes(encode(record))
    assert evidence.main([path]) != 0
