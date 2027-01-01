"""Pin the engine and avoid PYTHONPATH shadowing in generated-corpus experiments."""
import subprocess
from pathlib import Path

I1 = "836e2281ea38ac667b2d9be35febacff4c8d0d9d"


def check_engine():
    from beta_engine.experiment_gen2 import l5store

    root = Path.cwd().resolve()
    src = root / "src/beta_engine/experiment_gen2/l5store.py"
    if (Path(l5store.__file__).resolve() != src or
            subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != I1):
        raise ValueError("use pristine I1 as working directory and Python engine")
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "src", "tests"], check=True)
    extra = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard",
                                     "--", "src", "tests"])
    if extra:
        raise ValueError("untracked I1 code")
    return I1
