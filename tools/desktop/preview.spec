# Windows-only one-folder build. Non-code resources are staged beside the exe,
# except the two files that Gen II reads beside its own modules.
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).resolve().parents[1]
a = Analysis(
    [str(root / "tools/desktop/launcher.py")],
    pathex=[str(root / "src")],
    datas=[(str(root / "src/beta_engine/experiment_gen2/fax_reference_season_v03.json"),
            "beta_engine/experiment_gen2"),
           # Without its record the engine does not load the native module.
           (str(root / "src/beta_engine/experiment_gen2/_g2_canonical.build.json"),
            "beta_engine/experiment_gen2")],
    hiddenimports=collect_submodules("beta_engine") + [
        "uvicorn.loops.asyncio", "uvicorn.protocols.http.h11_impl", "uvicorn.lifespan.on",
    ],
    runtime_hooks=[str(root / "tools/desktop/leave_trace.py")],
    excludes=["pytest", "playwright", "tests"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SquashEnginePreview",
          console=True, contents_directory="_internal")
coll = COLLECT(exe, a.binaries, a.datas, name="SquashEnginePreview")
