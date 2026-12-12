"""Optional CPython 3.11 comparator for freshly read FAX inputs. EXPERIMENT ONLY.

Build once with python -m beta_engine.experiment_gen2.fax_canonical.
A missing build or any unsupported representation uses the original K-24 path.
"""

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import sysconfig
import tempfile
from functools import lru_cache
from pathlib import Path

_SOURCE = Path(__file__).resolve().with_suffix(".cpp")


def _binary():
    version = hashlib.sha256(_SOURCE.read_bytes()).hexdigest()
    filename = "_fax_canonical" + sysconfig.get_config_var("EXT_SUFFIX")
    return _SOURCE.parents[3] / "build" / "fax_k24" / version / filename


@lru_cache(maxsize=1)
def _load():
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 11):
        return None
    try:
        target = _binary()
        if not target.is_file():
            return None
        spec = importlib.util.spec_from_file_location("_fax_canonical", target)
        if not spec or not spec.loader:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.compare
    except (ImportError, OSError, AttributeError):
        return None


def canonical_matches(event, text):
    """Only for an unexposed JSON-validated slot, before any user mutation."""
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
        CalendarNativeSportingWeek,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    if type(event) is not CalendarNativeSportingWeek and (
        type(event) is not GlobalSlot
        or event.schema_version != "calendar_global_slot.v4"
    ):
        return False
    compare = _load()
    if compare is None:
        return False
    try:
        direct = event.model_dump_json(warnings="error")
        # Pydantic can render a non-finite float as null, unlike json.dumps.
        # The small authority templates contain untyped dictionaries whose
        # nulls survive exclude_none. Check them with CPython directly.
        if "null" in direct:
            if type(event) is not GlobalSlot:
                return False
            for authority in event.authorities:
                json.dumps(authority.model_dump(mode="python"), allow_nan=False)
            # On the rest of the slot every null must disappear after
            # dropping Python None. Ambiguity selects the original encoder.
            if "null" in event.model_dump_json(
                warnings="error", exclude_none=True, exclude={"authorities"}
            ):
                return False
        return compare(direct, text)
    except (ValueError, TypeError):
        return False


if __name__ == "__main__":
    target = _binary()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Never overwrite a mapped extension while another interpreter is reading it.
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        binary = Path(tmp) / target.name
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-shared",
                "-fPIC",
                "-O3",
                "-I" + sysconfig.get_path("include"),
                str(_SOURCE),
                "-o",
                str(binary),
            ],
            check=True,
        )
        os.replace(binary, target)
    print(target)
