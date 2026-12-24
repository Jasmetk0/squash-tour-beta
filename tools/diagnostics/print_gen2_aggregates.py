"""Print the per-season results of a Gen II measurement from GitHub job logs or a folder of JSON files.

    gh api repos/OWNER/REPO/actions/jobs/JOB/logs > job.log
    python tools/diagnostics/print_gen2_aggregates.py job.log
    python tools/diagnostics/print_gen2_aggregates.py results/gen2-long-A-final
"""

import json
import re
import sys
from pathlib import Path


def load(source: Path) -> dict[str, dict]:
    if source.is_dir():
        return {str(p.relative_to(source)): json.loads(p.read_text()) for p in sorted(source.rglob("*.json"))}
    found = re.findall(r"AGGREGATE (\S+) (\{.*\})", source.read_text(errors="replace"))
    return {name: json.loads(text) for name, text in found}


def show(name: str, data: dict) -> None:
    if "season" in data and "phases" in data:
        save = sum(phase.get("save_s", 0) for phase in data["phases"].values())
        print(
            f"{name}: {data['wall_s']:.0f} s, CPU {data['cpu_s']:.0f} + {data['helpers_cpu_s']:.0f} s, Save {save:.0f} s,"
            f" main {data['main_rss_mib']} MiB, tree {data['tree_peak_mib']} MiB, WAL {data['wal_peak_bytes'] / 2**20:.1f} MiB,"
            f" database {data['db_bytes'] / 2**20:.0f} MiB, head {data['head'][1][:8]}"
        )
        for key in ("activity", "population"):
            if key in data:
                print(f"    {key}: {json.dumps(data[key])}")
    elif "recover" in data:
        for step, value in data["recover"].items():
            if isinstance(value, dict) and "wall_s" in value:
                print(f"{name}: {step} {value['wall_s']:.1f} s, main peak {value.get('main_peak_mib')} MiB")
        print(f"{name}: continuation {json.dumps(data.get('continue'))}")
    else:
        print(f"{name}: {json.dumps(data)[:600]}")


if __name__ == "__main__":
    for argument in sys.argv[1:]:
        print(f"== {argument}")
        for name, data in load(Path(argument)).items():
            show(name, data)
