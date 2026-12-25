"""Launch the isolated model exercise. Only the private child process sees the two shadow modules.

Bind the five infix powers to a callable in disposable copies. This lets host and
candidate use the same domain code, including the independent stamina audit.
"""

import argparse
from importlib.util import spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

MATCHES = Path(__file__).resolve().parents[2] / "src/beta_engine/domain/matches"
SUBSTITUTIONS = {
    "match_engine": [("(1.0 - fills[dimension]) ** 2.2", "_power(1.0 - fills[dimension], 2.2)")],
    "stamina": [("match_fill**0.7", "_power(match_fill, 0.7)")]
    + [
        (f"(1 - fills[StaminaDimension.{name}]) ** 2.2", f"_power(1 - fills[StaminaDimension.{name}], 2.2)")
        for name in ("EXPLOSIVE", "RALLY", "MATCH")
    ],
}


def _copy(folder, name):
    text = (MATCHES / (name + ".py")).read_text(encoding="utf-8")
    for before, after in SUBSTITUTIONS[name]:
        if text.count(before) != 1:
            raise RuntimeError(f"Stamina call site changed in {name}")
        text = text.replace(before, after)
    target = folder / (name + ".py")
    target.write_text(text + "\n_power = pow\n", encoding="utf-8")
    return target


class _Copies:
    def __init__(self, folder):
        self.paths = {"beta_engine.domain.matches." + name: _copy(folder, name) for name in SUBSTITUTIONS}
        if self.paths.keys() & sys.modules.keys():
            raise RuntimeError("Start a fresh process for the math trial")

    def find_spec(self, fullname, path, target=None):
        if fullname in self.paths:
            return spec_from_file_location(fullname, self.paths[fullname])
        return None


def _exercise(folder, args):
    copies = _Copies(folder)
    sys.meta_path.insert(0, copies)
    try:
        from tools.rng_v3 import model_trials
    finally:
        sys.meta_path.remove(copies)
    for name, file in copies.paths.items():
        if Path(sys.modules[name].__file__) != file:
            raise RuntimeError("Expected disposable module")
    return model_trials.run(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--accelerate", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        print(json.dumps(_exercise(Path(folder), args), indent=2))


if __name__ == "__main__":
    main()
