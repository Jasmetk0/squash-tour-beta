"""Component guards for the input to the real HTTP checkpoint decode tests."""

import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

import pytest

from tests.api import test_checkpoint_decode_cpu_reuse as decode

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "W52 #1.db"
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.execute("PRAGMA user_version=7")
    return path


def version(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("PRAGMA user_version").fetchone()[0]


def test_a_committed_wal_change_invalidates_reuse_without_changing_the_main_file(tmp_path, source):
    before = source.read_bytes()
    first = tmp_path / "first.db"
    signature = decode._copy_input(source, first)
    assert version(first) == 7
    with closing(sqlite3.connect(source)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("PRAGMA user_version=122")
        writer.commit()
        assert source.read_bytes() == before and Path(str(source) + "-wal").stat().st_size
        with pytest.raises(AssertionError, match="Prepared database or checkpoint settings changed"):
            decode.raw_checkpoint.__wrapped__(tmp_path, source, (signature, "old payload"))
        assert version(tmp_path / "decode-cpu-reuse.db") == version(source) == 122
        assert version(first) == 7


@pytest.mark.parametrize("prefix", ["BETA_ENGINE_", "GLOBAL_SLOT_", "SAVED_V2_", "SQUASH_", "G2_"])
def test_a_changed_runtime_setting_cannot_reuse_a_checkpoint(tmp_path, source, monkeypatch, prefix):
    signature = decode._copy_input(source, tmp_path / "before.db")
    monkeypatch.setenv(prefix + "INPUT_GUARD_TEST", "different")
    with pytest.raises(AssertionError, match="Prepared database or checkpoint settings changed"):
        decode.raw_checkpoint.__wrapped__(tmp_path, source, (signature, "old payload"))


def test_only_private_copies_change_between_consumers(tmp_path, source):
    first = tmp_path / "first.db"
    signature = decode._copy_input(str(source), first)
    with closing(sqlite3.connect(first)) as writer:
        writer.execute("PRAGMA user_version=101")
        writer.commit()
    assert signature == decode._copy_input(source, tmp_path / "second.db")
    assert version(first) == 101 and version(tmp_path / "second.db") == version(source) == 7


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_an_occupied_clone_or_sidecar_is_never_claimed(tmp_path, source, suffix):
    occupied = tmp_path / ("copy.db" + suffix)
    occupied.write_bytes(b"other test")
    with pytest.raises(FileExistsError):
        decode._copy_input(source, tmp_path / "copy.db")
    assert occupied.read_bytes() == b"other test"


def test_a_missing_or_corrupt_database_is_not_substituted(tmp_path):
    absent = tmp_path / "missing.db"
    target = tmp_path / "copy.db"
    with pytest.raises(sqlite3.OperationalError):
        decode._copy_input(absent, target)
    assert not absent.exists() and not target.exists()
    absent.write_bytes(b"not a SQLite database")
    with pytest.raises(sqlite3.DatabaseError):
        decode._copy_input(absent, target)
    assert not target.exists() and absent.read_bytes() == b"not a SQLite database"


def test_interruption_clears_both_stale_and_partially_rebuilt_prefixes(
    tmp_path_factory, source, monkeypatch,
):
    memo = decode._memo()

    def populate():
        memo.remember([b"head", b"event"], [None, sha256(b"interrupted")])
        assert memo.size() == 1

    def interrupt(path):
        assert memo.size() == 0 and version(path) == 7
        populate()
        raise InterruptedError("checkpoint preparation stopped")

    memo.clear()
    try:
        populate()
        monkeypatch.setattr(decode, "_build_checkpoint", interrupt)
        with pytest.raises(InterruptedError, match="checkpoint preparation stopped"):
            decode._checkpoint_input.__wrapped__(tmp_path_factory, source)
        assert memo.size() == 0 and version(source) == 7
    finally:
        memo.clear()


def test_an_unknown_clone_provider_is_never_trusted(tmp_path):
    class Unverified:
        def clone(self, path):
            pytest.fail("Unverified clone provider was called")

    path = tmp_path / "untrusted.db"
    with pytest.raises(TypeError, match="sealed seed"):
        decode._copy_input(Unverified(), path)
    assert not path.exists()


@pytest.mark.parametrize("stuck", [False, True])
def test_checkpoint_startup_failure_stops_the_server_before_disposing_the_pool(tmp_path, monkeypatch, stuck):
    from types import SimpleNamespace

    calls = []

    class Server:
        def __enter__(self):
            raise InterruptedError("startup")

        def __exit__(self, *_):
            pytest.fail("The context was never entered")

    def join(timeout):
        assert server.server.should_exit is True
        calls.append("join")

    server = Server()
    server.server = SimpleNamespace(should_exit=False)
    server.thread = SimpleNamespace(is_alive=lambda: stuck or not calls, join=join)
    engine = SimpleNamespace(dispose=lambda: calls.append("dispose"))
    runtime = SimpleNamespace(repository=SimpleNamespace(_engine=engine))
    server.app = SimpleNamespace(state=SimpleNamespace(runtime=runtime))
    monkeypatch.setattr(decode, "ApiServer", lambda database_url: server)
    if stuck:
        with pytest.raises(RuntimeError, match="server did not stop"):
            decode._build_checkpoint(tmp_path / "input.db")
        assert calls == ["join"]
    else:
        with pytest.raises(InterruptedError, match="startup"):
            decode._build_checkpoint(tmp_path / "input.db")
        assert calls == ["join", "dispose"]
