"""Build a source-identified portable Windows candidate; not an official release."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from tools.desktop.check_build_dependencies import LOCK, verify_build_dependencies

# The one reviewed input of the Gen II FAX season; the engine checks its fingerprint.
FAX_DESIGN = Path("src/beta_engine/experiment_gen2/fax_reference_season_v03.json")


def stage_preview_config(root: Path, destination: Path) -> int:
    """Stage only pinned built-in FAX and core seed files from the build commit."""
    manifest = json.loads((root / "tools/desktop/preview_config.json").read_text(encoding="utf-8"))
    rows = subprocess.check_output(["git", "ls-tree", "-rz", "HEAD", "--", "config"], cwd=root)
    tracked = {}
    for row in rows.split(b"\0"):
        if row:
            meta, name = row.split(b"\t", 1)
            tracked[name.decode("utf-8")] = meta.decode("ascii")
    if not manifest or (destination / "config").exists():
        raise ValueError("Require a fresh preview and a populated config manifest")
    for path, oid in manifest.items():
        if tracked.get(path) != f"100644 blob {oid}" or not path.endswith(".json"):
            raise ValueError(f"Unreviewed config version or mode: {path}")
    for path, oid in manifest.items():
        data = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=root)
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    actual = {p.relative_to(destination).as_posix() for p in (destination / "config").rglob("*") if p.is_file()}
    if actual != set(manifest):
        raise ValueError("Unexpected portable configuration")
    return len(manifest)


def tracked_copy(root: Path, destination: Path, prefix: str) -> None:
    if prefix != "src":
        raise ValueError("Only source code can use tracked_copy")
    paths = subprocess.check_output(["git", "ls-files", "-z", "--", prefix], cwd=root)
    for raw in paths.split(b"\0"):
        if not raw:
            continue
        path = Path(raw.decode("utf-8"))
        source = root / path
        if source.is_symlink() or (source.suffix not in (".py", ".cpp", ".hpp") and path != FAX_DESIGN):
            raise ValueError("Do not distribute linked files or non-source resources: " + str(path))
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def verify_native_module(package: Path) -> dict:
    """The packaged module is the recorded one and finds every library it needs on another computer."""
    import pefile

    from beta_engine.experiment_gen2.native_target import RECORD, file_objection

    folder = package / "_internal/beta_engine/experiment_gen2"
    record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
    if objection := file_objection(folder / record["module"]):
        raise ValueError("Native module in the package: " + objection)
    with pefile.PE(folder / record["module"]) as image:
        needed = {entry.dll.decode("ascii").lower() for entry in image.DIRECTORY_ENTRY_IMPORT}
    shipped = {path.name.lower() for path in (package / "_internal").glob("*.dll")}
    missing = sorted(name for name in needed - shipped
                     if name != "kernel32.dll" and not name.startswith("api-ms-win-"))
    if missing:
        raise ValueError("The native module needs libraries that the package lacks: " + ", ".join(missing))
    return record


def main():
    root = Path(__file__).resolve().parents[2]
    if sys.platform != "win32":
        raise SystemExit("Build on Windows; PyInstaller does not cross-compile Windows executables.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    # Build outputs are ignored; a dirty source checkout is never labelled as HEAD.
    if subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=root, check=False).returncode:
        raise SystemExit("Commit source changes before building an identified package.")
    verify_build_dependencies()
    subprocess.run([sys.executable, "-I", str(root / "tools/build_gen2_canonical.py"), "--check"], check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    str(root / "tools/desktop/preview.spec")], cwd=root, check=True)
    package = root / "dist/SquashEnginePreview"
    native = verify_native_module(package)
    config_count = stage_preview_config(root, package)
    # Existing engine provenance inspects source bytes. Preserve the exact
    # tracked source alongside the frozen runtime rather than inventing a hash.
    tracked_copy(root, package, "src")
    shutil.copytree(root / "web/dist", package / "web/dist")
    shutil.copyfile(root / "Spustit_Squash_Engine.bat", package / "Spustit_Squash_Engine.bat")
    shutil.copyfile(root / "tools" / "desktop" / "Spustit_Squash_Engine_Gen2.bat", package / "Spustit_Squash_Engine_Gen2.bat")
    shutil.copyfile(root / "Zalohovat_Squash_Engine.bat", package / "Zalohovat_Squash_Engine.bat")
    (package / "docs").mkdir()
    shutil.copyfile(root / "docs/WINDOWS_PREVIEW.md", package / "docs/WINDOWS_PREVIEW.md")
    shutil.copyfile(root / "docs/PRE_ALPHA_TEST_POLICY.md", package / "docs/PRE_ALPHA_TEST_POLICY.md")
    dependencies = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)
    # Fingerprint the exact shipped bytes; Windows text writes would change LF
    # to CRLF after hashing and make the manifest's on-disk checksum disagree.
    (package / "build-dependencies.txt").write_bytes(dependencies.encode("utf-8"))
    lock_bytes = LOCK.read_bytes()
    (package / "build-dependencies.lock.txt").write_bytes(lock_bytes)
    metadata = {
        "format": "squash-desktop-preview.v1", "source_commit": commit,
        "label": "Internal FAX-only preview", "config_files": config_count,
        "python": sys.version, "platform": sys.platform, "native_module": native,
        "dependency_fingerprint": hashlib.sha256(dependencies.encode()).hexdigest(),
        "dependency_lock_fingerprint": hashlib.sha256(lock_bytes).hexdigest(),
    }
    (package / "build-info.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("Prepared " + str(package))


if __name__ == "__main__":
    main()
