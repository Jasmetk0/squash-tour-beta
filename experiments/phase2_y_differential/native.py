"""Build from an extracted commit. Never search other checkouts for extensions."""

import hashlib
import json
import runpy
import sysconfig
from pathlib import Path

from .compare import unique

PACKAGE = Path("src/beta_engine/experiment_gen2")
BUILDER = "tools/build_gen2_canonical.py"


class NativeUnavailable(Exception):
    """The requested native measurement must not run as Python."""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_files(root, proof=None):
    """Stricter than packaged mode. Require a unique local binary AND sources."""
    package = root / PACKAGE
    suffix = sysconfig.get_config_var("EXT_SUFFIX")
    if not suffix:
        raise NativeUnavailable("missing CPython ABI")
    binary = package / ("_g2_canonical" + suffix)
    target = package / "native_target.py"
    record_path = package / "_g2_canonical.build.json"
    try:
        sources = [*package.glob("*.cpp"), *package.glob("*.hpp")]
        binaries = [
            p
            for p in package.glob("_g2_canonical*")
            if p.suffix.lower() in {".pyd", ".so"}
        ]
        if (
            binaries != [binary]
            or package / "canonical_writer.cpp" not in sources
            or any(
                p.is_symlink()
                or not p.is_file()
                or p.resolve().parent != package.absolute()
                for p in (target, record_path, binary, *sources)
            )
        ):
            raise NativeUnavailable("missing, linked or ambiguous build member")
        spec = runpy.run_path(str(target))
        record = json.loads(record_path.read_bytes(), object_pairs_hook=unique)
        sources_hash = spec["source_digest"](package)
        if (
            not spec["supported_target"]()
            or not sources_hash
            or not binary.stat().st_size
            or record != spec["build_record"](binary, sources_hash)
            or spec["file_objection"](binary)
        ):
            raise NativeUnavailable("unsupported ABI or build record mismatch")
        found = dict(record=record, sha256=sha(binary), target=sha(target), abi=suffix)
        if proof is not None and found != proof:
            raise NativeUnavailable("build changed since preflight")
        return found
    except (OSError, KeyError, ValueError, SyntaxError) as error:
        raise NativeUnavailable("invalid native files") from error
