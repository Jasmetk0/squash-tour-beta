"""The only entry to the compiled extension ``_g2_canonical``.

Everything it does also exists in Python and gives the same bytes and numbers.
A caller asks here and falls back to Python on ``ImportError``. The extension is
used only if

* this Python build and platform are supported,
* the file is the one that ``tools/build_gen2_canonical.py`` built, checked and
  recorded, from the sources that lie next to it (a packaged application has
  the record, but no sources there). This is checked before it is loaded,
* it offers every function of this version, and
* it repeats a few known results of the Python reference exactly.

So a missing, damaged, foreign or outdated file costs speed, never a career.
``SQUASH_GEN2_NATIVE=0`` leaves it out for one start, also in helper processes.
A ``verify`` switch still insists on it and fails without it.
"""

import json
import logging
import multiprocessing
import os
import sys
from importlib.machinery import EXTENSION_SUFFIXES
from pathlib import Path

from beta_engine import experiment_gen2
from beta_engine.experiment_gen2.native_target import file_objection, supported_target

FLAG = "SQUASH_GEN2_NATIVE"
FUNCTIONS = ("encode", "model_plan", "encode_model", "match_rng", "share_field_sets", "compact_values",
             "graph_table", "encode_graph", "decode_graph", "content_bytes")
ABSENT = "it is not installed"
_judged = None  # (the module object or None, why it is not used or None), replaced as a whole


def _repeats_the_reference(module):
    from beta_engine.core.rng import DeterministicRng
    from beta_engine.core.types import Seed, SeedScope

    record = {"z": [None, False, 5e-324, 1e-7, 0.1], "\U0010ffff": -0.0, "a": 2**63 - 1, 'q"\\\n': "ěšč"}
    expected = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if module.encode(record) != expected or module.encode(2**63) is not None:
        return False
    native, reference = (
        make(Seed(20301224)).branch(SeedScope.MATCH, "check", 1) for make in (module.match_rng, DeterministicRng))

    def draws(rng):
        return repr((rng.seed, rng.derive(SeedScope.MATCH, "a", 2), rng.random(), rng.uniform(-1.5, 2.5),
                     [rng.randint(0, 10**6) for _ in range(5)], rng.choice(("x", "y", "z"))))

    return draws(native) == draws(reference)


def _objection(module):
    """Why this module is not used, or None."""
    if getattr(module, "WRITER_API", None) != 1 or getattr(module, "PY_MINOR", None) != sys.version_info.minor:
        return "it belongs to another version of Python or of the engine"
    if missing := [name for name in FUNCTIONS if not callable(getattr(module, name, None))]:
        return "it lacks " + ", ".join(missing)
    try:
        if _repeats_the_reference(module):
            return None
    except Exception as failure:  # whatever a damaged build does here, Python can do the work
        return "its check failed: " + type(failure).__name__
    return "it does not repeat the results of the Python reference"


def _load():
    """The extension beside this file and why it is not used, or None."""
    folder = Path(__file__).parent
    files = [path for suffix in EXTENSION_SUFFIXES if (path := folder / ("_g2_canonical" + suffix)).is_file()]
    if not files:
        return None, ABSENT
    if objection := file_objection(files[0]):
        return None, objection
    try:
        from beta_engine.experiment_gen2 import _g2_canonical as module
    except (ImportError, OSError) as failure:
        return None, "the system refused it: " + str(failure)
    return module, _objection(module)


def _judge(present):
    """Check the extension once and say so if a file is there that cannot be used."""
    module, objection = (present, _objection(present)) if present is not None else _load()
    if objection not in (None, ABSENT) and multiprocessing.parent_process() is None:
        logging.getLogger(__name__).warning("Gen II works without the native module: %s", objection)
    return module, objection


def _require_native_allowed():
    if os.environ.get(FLAG, "1") == "0":
        raise ImportError("The native module is switched off")
    if not supported_target():
        raise ImportError("Unsupported CPython build or platform")


def native_module():
    """The checked extension. ``ImportError`` says why Python does the work instead."""
    _require_native_allowed()
    global _judged
    present, judged = getattr(experiment_gen2, "_g2_canonical", None), _judged
    if judged is None or judged[0] is not present:
        judged = _judged = _judge(present)
    module, objection = judged
    if objection is not None:
        raise ImportError("The native module is not used: " + objection)
    return module


def native_status():
    """One line for a log: what does the work in this process."""
    try:
        module = native_module()
    except ImportError as reason:
        return f"Python only. {reason}"
    return "native module in use: " + Path(module.__file__).name
