"""ABI and identity of the compiled extension, shared by its builder and its loader."""
import hashlib
import json
import platform
import sys
import sysconfig


def supported_target():
    if sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, 11), (3, 12)}:
        return False
    if sys.maxsize != (1 << 63) - 1 or sysconfig.get_config_var("Py_DEBUG"):
        return False
    machine = platform.machine().lower()
    if sys.platform == "win32":
        return machine in {"amd64", "x86_64"} and sysconfig.get_platform() == "win-amd64"
    return sys.platform == "linux" and machine in {"amd64", "x86_64", "aarch64"}


RECORD = "_g2_canonical.build.json"  # beside the extension


def build_record(module, sources):
    """What the builder writes down about the file it has checked."""
    return {"module": module.name, "sha256": hashlib.sha256(module.read_bytes()).hexdigest(), "sources": sources}


def file_objection(module):
    """Why this file must not even be loaded, or None. Damaged machine code can end the whole process."""
    try:
        record = json.loads((module.parent / RECORD).read_text(encoding="utf-8"))
        found = build_record(module, source_digest(module.parent))
    except (OSError, ValueError):
        return "nothing says how it was built, run tools/build_gen2_canonical.py --replace"
    if not isinstance(record, dict) or any(record.get(name) != found[name] for name in ("module", "sha256")):
        return "the file differs from the one that was built and checked"
    if found["sources"] not in (None, record.get("sources")):
        return "it was built from other sources, run tools/build_gen2_canonical.py --replace"
    return None


def source_digest(folder):
    """SHA-256 of the C++ sources in this folder, None where there are none, as in a packaged application."""
    files = sorted((*folder.glob("*.cpp"), *folder.glob("*.hpp")), key=lambda path: path.name)
    if not files:
        return None
    digest = hashlib.sha256()
    for path in files:
        content = path.read_bytes()
        digest.update(f"{path.name}\0{len(content)}\0".encode())
        digest.update(content)
    return digest.hexdigest()
