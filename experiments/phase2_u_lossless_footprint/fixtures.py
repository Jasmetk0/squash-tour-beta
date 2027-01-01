"""Run X's pinned small fixture builder against the pristine I1 worktree."""

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

I1 = "836e2281ea38ac667b2d9be35febacff4c8d0d9d"
X = "5d4b5d905272a063625f0c1383f2cf9d913aaf51"


def generate(directory, weeks):
    if subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() != I1:
        raise RuntimeError("run in I1")
    subprocess.run(
        ["git", "diff", "--exit-code", "HEAD", "--", "tests", "src"], check=True
    )
    directory.mkdir(exist_ok=True, parents=True)
    src = directory / f"x{weeks}.py"
    with src.open("xb") as file:
        subprocess.run(
            ["git", "show", f"{X}:experiments/phase2_x_storage/corpus.py"],
            stdout=file,
            check=True,
        )
    spec = importlib.util.spec_from_file_location("u_corpus", src)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    result = mod.generate(directory, weeks)
    with (
        (directory / f"w{weeks}.sqlite").open("xb") as out,
        result.path.open("rb") as db,
    ):
        shutil.copyfileobj(db, out)
    print(
        json.dumps(
            {
                k: result.report[k]
                for k in (
                    "profile",
                    "synthetic",
                    "population",
                    "matches",
                    "rallies",
                    "views_sha256",
                )
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("weeks", type=int, choices=[52, 61])
    args = parser.parse_args()
    generate(args.directory, args.weeks)
