"""Generate sanitized evidence from one completed supervised numerical trial."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prefix", type=Path, required=True)
    p.add_argument("--players", type=int, required=True)
    p.add_argument("--years", type=int, required=True)
    p.add_argument("--matches", type=int, required=True)
    p.add_argument("--runtime-source", required=True, help="exact source commit for product files")
    a = p.parse_args()
    if not __debug__:
        p.error("Evidence verification needs Python assertions enabled")
    rows = [json.loads(line) for line in Path(str(a.prefix) + "-progress.jsonl").read_text().splitlines()]
    trace = [json.loads(line) for line in Path(str(a.prefix) + "-resources.jsonl").read_text().splitlines()]
    assert rows[0]["generated_only"] and rows[1]["population"] == a.players
    terminal = [item for item in rows if item["stage"] == "season_cold_verified"][-1]
    audit = rows[-1]
    assert terminal["match_count"] == a.matches and terminal["completed"] == a.years
    assert audit["stage"] == "independent_audit" and audit["audit"]["anchor"] == "not-used"
    assert audit["audit"]["head"] == terminal["saved_revision"] and audit["audit"]["revisions"] == terminal["revisions"] - 1
    assert trace[-1]["stage"] == "exit" and trace[-1]["process_exit"] == 0
    s = [x for x in trace if x["stage"] == "sample"]
    evidence = {
        "runtime_source_commit": a.runtime_source,
        "admission": "reviewed synthetic editions, manual intake not automatic AI",
        "same_executable_mode_verified": "Linux Python default native engine",
        "milestones": [{k: v for k, v in r.items() if k != "directory"} for r in rows],
        "resource": {
            "sample_count": len(s),
            "sampled_tree_rss_peak_kib": max(r["tree_rss_kib"] for r in s),
            "sampled_memory_available_min_kib": min(r["mem_available_kib"] for r in s),
            "sampled_wal_peak_bytes": max(r["sqlite"].get("career.sqlite-wal", 0) for r in s),
            "sampled_sqlite_peak_bytes": max(r["sqlite"].get("career.sqlite", 0) for r in s),
            "cgroup_stats_available": trace[-1]["cgroup"]["available"],
            "complete_wall_s": trace[-1]["elapsed_s"],
            "reaped_cpu_s": trace[-1]["reaped_cpu_s"],
            "child_hwm_kib": trace[-1]["max_reaped_child_rss_kib"],
            "process_exit": trace[-1]["process_exit"],
            "io_block_inputs": trace[-1]["io_block_inputs"],
            "io_block_outputs": trace[-1]["io_block_outputs"],
        },
    }
    directory = Path(rows[0]["directory"])
    assert directory.parent == Path("/tmp") and directory.name.startswith("generated-multi-seasons-")
    assert directory.is_dir() and not directory.is_symlink()
    source = directory / "career.sqlite"
    assert source.is_file() and not source.is_symlink()
    with source.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == terminal["sqlite_sha256"]
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
