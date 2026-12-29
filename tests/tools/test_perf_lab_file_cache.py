"""Private page-cache observations must be verified, scoped and optional."""

import hashlib
import mmap
import os
import sys

import pytest

from tools.gen2_perf_lab import file_cache


def test_reject_unsupported_environment(monkeypatch, tmp_path):
    monkeypatch.setattr(file_cache.sys, "platform", "win32")
    with pytest.raises(RuntimeError, match="requires Linux"):
        file_cache.cold_copy(tmp_path / "source")


@pytest.mark.skipif(sys.platform != "linux", reason="Linux mincore")
def test_mincore_handles_partial_pages_without_changing_content(tmp_path):
    data = b"abc" * (mmap.PAGESIZE // 2)
    copy = tmp_path / "copy"
    copy.write_bytes(data)
    with copy.open("rb") as stream:
        assert 0 <= file_cache._resident(stream, len(data)) <= 2
    assert hashlib.sha256(copy.read_bytes()).digest() == hashlib.sha256(data).digest()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux fadvise")
def test_only_the_new_copy_may_be_evicted(monkeypatch, tmp_path):
    path = tmp_path / "unsuitable"
    path.touch()
    monkeypatch.setattr(file_cache.os, "posix_fadvise", lambda *args: pytest.fail(str(args)))
    with pytest.raises(ValueError, match="non-empty"):
        file_cache.cold_copy(path)
    path.write_bytes(b"content")
    link = tmp_path / "alias"
    link.symlink_to(path)
    with pytest.raises(ValueError, match="regular"):
        file_cache.cold_copy(link)
    alias = tmp_path / "hardlink"
    alias.hardlink_to(path)
    with pytest.raises(ValueError, match="private"):
        file_cache.cold_copy(path)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux fadvise")
@pytest.mark.parametrize("left", [0, 1])
def test_eviction_must_be_confirmed(monkeypatch, tmp_path, left):
    path = tmp_path / "copy"
    path.write_bytes(b"test")
    observed = iter((1, left))
    calls = []

    def evict(fd, offset, length, mode):
        assert os.path.samestat(path.stat(), os.fstat(fd))
        calls.append((offset, length, mode))

    monkeypatch.setattr(file_cache, "_resident", lambda *_: next(observed))
    monkeypatch.setattr(file_cache.os, "posix_fadvise", evict)
    if left:
        with pytest.raises(RuntimeError, match="resident pages"):
            file_cache.cold_copy(path)
    else:
        assert file_cache.cold_copy(path) == {
            "mode": "linux-mincore",
            "page_bytes": mmap.PAGESIZE,
            "pages": 1,
            "resident_before": 1,
            "resident_after": 0,
        }
    assert calls == [(0, 0, os.POSIX_FADV_DONTNEED)]
    assert path.read_bytes() == b"test"
