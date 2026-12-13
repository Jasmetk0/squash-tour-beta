"""Reproduce the six shared sources from exact scoped commits in a disposable runner."""
from pathlib import Path
import subprocess
import tempfile

BASE = "8b3d82421865dd508b99688b03926dd210caa303"
READY = "a35a611d499ef333b09ba3311ac4858944ee47af"
FAX = "7ce7971762d6c6d839c69a79bcf7136c94d911a1"
SHARED = [
    "src/beta_engine/api/gen2_admin.py",
    "src/beta_engine/application/calendar_tour_service.py",
    "src/beta_engine/domain/tournaments/calendar_global_slots.py",
    "src/beta_engine/experiment_gen2/internal.py",
    "src/beta_engine/experiment_gen2/runtime_l2.py",
    "src/beta_engine/experiment_gen2/runtime_l5.py"
]
REPORTS = {
    ".github/workflows/gen2-fax-stack.yml",
    "tools/verify_fax_stack.py",
    "tools/check_fax_stack_sources.py",
}
SERVICE = "src/beta_engine/application/calendar_tour_service.py"


def sources(folder, ref):
    raw = subprocess.check_output(["git", "-C", folder, "ls-tree", "-r", "-z", ref])
    return {path.decode(): spec for spec, path in (
        row.split(b"\t", 1) for row in raw.split(b"\0") if row
    )}


def read(folder, ref, name):
    return subprocess.check_output(["git", "-C", folder, "show", f"{ref}:{name}"])


def without_redundant_alias(body):
    """Use #2171's project_edition for both projections. Keep #2169's entry work."""
    before, marker, after = body.partition(b"    def _inspection_from_context(")
    assert marker
    block, entry, rest = after.partition(b"        entry = {}")
    assert entry
    for old, new in [
        (b"                results = edition_results(a, event)\n", b""),
        (b"                            results,\n", b"                            edition_results(a, event),\n"),
        (b"                    for r in results:\n", b"                    for r in edition_results(a, event):\n"),
    ]:
        assert block.count(old) == 1
        block = block.replace(old, new)
    return before + marker + block + entry + rest


def check_shared(name):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp, "base")
        fax = Path(tmp, "fax")
        ready = Path(tmp, "ready")
        base.write_bytes(read(".stack-base", BASE, name))
        fax.write_bytes(read(".", FAX, name))
        ready.write_bytes(read(".stack-ready", READY, name))
        cmd = ["git", "merge-file", "-p", fax, base, ready]
        if name == SERVICE:
            conflict = subprocess.run(cmd, capture_output=True)
            assert conflict.returncode > 0 and b"<<<<<<<" in conflict.stdout
            fax.write_bytes(without_redundant_alias(fax.read_bytes()))
        resolved = subprocess.check_output(cmd)
        assert resolved == Path(name).read_bytes(), name
        print("STACK_FILE_OK", name, "resolved" if name == SERVICE else "clean", flush=True)


def main():
    base = sources(".stack-base", BASE)
    ready = sources(".stack-ready", READY)
    fax = sources(".", FAX)
    current = sources(".", "HEAD")
    assert base.keys() <= ready.keys() and base.keys() <= fax.keys()
    left = {key for key, value in ready.items() if value != base.get(key)}
    right = {key for key, value in fax.items() if value != base.get(key)}
    assert (len(left), len(right), left & right) == (36, 104, set(SHARED))
    assert current.keys() == fax.keys() | ready.keys() | REPORTS
    for name in current.keys() - REPORTS - set(SHARED):
        expected = ready[name] if name in left else fax[name]
        assert current[name] == expected, name
    for name in SHARED:
        check_shared(name)
    print("STACK_VERIFIED", BASE, READY, FAX, "30 + 98 unchanged source blobs and 6 shared paths")


if __name__ == "__main__":
    main()
