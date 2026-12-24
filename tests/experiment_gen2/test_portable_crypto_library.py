"""The portable Windows application must find its own OpenSSL runtime and no other."""

import sys

import pytest

from beta_engine.experiment_gen2 import l5hash


@pytest.mark.parametrize("bundled", [True, False])
def test_windows_uses_only_the_library_of_its_own_runtime(tmp_path, monkeypatch, bundled):
    runtime = tmp_path / ("_internal" if bundled else "python/DLLs")
    foreign = tmp_path / ("python/DLLs" if bundled else "_internal")
    for folder in (runtime, foreign):
        folder.mkdir(parents=True)
    (foreign / "libcrypto-3.dll").write_bytes(b"foreign")
    monkeypatch.chdir(foreign)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "python"))
    monkeypatch.setattr(sys, "frozen", bundled, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_internal"), raising=False)
    assert l5hash._crypto_path() is None
    (runtime / "libcrypto-3.dll").write_bytes(b"own")
    assert l5hash._crypto_path() == str(runtime.resolve() / "libcrypto-3.dll")
