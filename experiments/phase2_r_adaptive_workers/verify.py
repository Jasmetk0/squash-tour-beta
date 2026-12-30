"""Audit published artifacts offline using complete rows and independent run identities."""

import json
from hashlib import sha256
from pathlib import Path
from .analysis import summarize
from .report import table
from .prepare import BASE, require
from .simulator import compare, fit_only


def verify_row(row, reference):
    require(
        row["schema"] == "r.v1" and row["base"] == BASE and len(row["head"]) == 40,
        "wrong pin",
    )
    require(
        row["status"] == "PASS" and row["reason"] == "exit" and row["code"] == 0,
        "failed leg",
    )
    metrics = row["metrics"]
    require(
        metrics["survivors"] == 0 and metrics["processes_total"] >= row["spawned"] + 1,
        "missing process",
    )
    require(
        abs(
            metrics["parent_cpu_ms"]
            + metrics["children_cpu_ms"]
            - metrics["tree_cpu_ms"]
        )
        < 1e-4,
        "CPU",
    )
    if row["backend"] == "zig":
        record = row["build"]["record"]
        require(
            record["sha256"] == row["native_sha256"]
            and record["sources"] == row["sources"],
            "native identity",
        )
    else:
        require(
            row["backend"] == "python"
            and row["native_sha256"] is None
            and row["build"] is None,
            "foreign backend",
        )
    require(not row["accepted"] or row["spawned"] > 0, "orphan offload")
    require(len(bytes.fromhex(row["signature"])) == 32, "signature")
    evidence = row["evidence"]
    require(evidence["rallies"] >= row["matches"] > 0, "logs")
    for key in ("result", "rng", "logs"):
        require(len(bytes.fromhex(evidence[key])) == 32, "digest")
    key = row["case"], row["seed"]
    observed = row["signature"], evidence, row.get("history"), row["matches"]
    require(reference.setdefault(key, observed) == observed, "sporting mismatch")
    if "worker" in row:
        require(
            row["worker"]["completed_pack"] >= row["accepted"], "accepted without child"
        )
    if row["mode"] in ("A", "B"):
        require(row.get("decisions"), "missing decision trail")
        eligible = sum(
            d["matches"]
            for d in row["decisions"]
            if d["use"] and not d.get("execute_refusal")
        )
        require(row["accepted"] <= eligible, "offload without admission")
        for d in row["decisions"]:
            require(
                0 <= d["keep"] <= min(4, d["cap"])
                and d["keep"] != 1
                and 0 <= d["queue"] <= 2,
                "admission",
            )
        if not row.get("costs"):
            require(not row["spawned"], "unfitted")


def audit(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    require(manifest["base"] == BASE, "manifest base")
    require(
        set(manifest["sha256"])
        == {p.name for p in folder.iterdir()} - {"manifest.json"},
        "incomplete manifest",
    )
    reference = {}
    rows = []
    seen = set()
    for name, expected in manifest["sha256"].items():
        require(Path(name).name == name, "file")
        raw = (folder / name).read_bytes().replace(b"\r\n", b"\n")
        require(sha256(raw).hexdigest() == expected, "changed " + name)
        if name.endswith(".jsonl"):
            series = [json.loads(line) for line in raw.splitlines()]
            require(series, "empty data")
            if name.startswith("paired-"):
                require(
                    all(row["head"] == manifest["comparison_head"] for row in series),
                    "comparison pin",
                )
                table(series)
                for r in series:
                    key = (r["case"], r["backend"], r["seed"], r["block"], r["mode"])
                    require(key not in seen, "duplicate comparison")
                    seen.add(key)
            # Pilot offsets differ from the final disjoint-bank design.
            signatures = {} if name.startswith("pilot-") else reference
            for row in series:
                verify_row(row, signatures)
            if name == "observer.jsonl":
                for row in series:
                    summarize([row])
            else:
                summarize(series)
            rows.extend(series)
    require(len(rows) == manifest["legs"], "missing rows")
    require(set(manifest["models"]) == {"python", "zig"}, "missing model")
    require(len(seen) == manifest["paired_legs"] > 0, "missing comparisons")
    attempts = json.loads((folder / "incomplete.json").read_text())
    for attempt in attempts.values():
        require(attempt[-1]["status"] == "FAIL", "missing failure")
        for r in attempt[:-1]:
            verify_row(r, reference)
        require(not attempt[-1]["metrics"]["survivors"], "orphan")
    for backend, name in manifest["models"].items():
        train = [
            row
            for row in rows
            if row["head"] == manifest["profile_head"] and row["case"] == "small"
        ]
        fit = (fit_only if backend == "zig" else compare)(
            train, train_seeds=[802], backend=backend
        )
        require(fit == json.loads((folder / name).read_text()), "irreproducible model")
        require(
            all(
                row.get("costs") == fit["costs"]
                for row in rows
                if row["backend"] == backend
                and row["mode"] in {"A", "B"}
                and row.get("costs")
            ),
            "wrong model",
        )
    return dict(
        legs=len(rows),
        matches=sum(r["matches"] for r in rows),
        rallies=sum(r["evidence"]["rallies"] for r in rows),
        spawned=sum(r["spawned"] for r in rows),
        accepted=sum(r["accepted"] for r in rows),
    )


if __name__ == "__main__":
    print(json.dumps(audit(Path(__file__).with_name("evidence"))))
