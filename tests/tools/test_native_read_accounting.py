"""Contract tests for the benchmark-only Linux process counters."""

from tools.gen2_controlled_bench import native_read_accounting as account
from tools.gen2_controlled_bench.native_worker_abba import summarise_rss


def _process(proc, pid, *, group, session, rss, state="S"):
    path = proc / str(pid)
    path.mkdir()
    (path / "stat").write_text(f"{pid} (a process ) name) {state} 0 {group} {session} 0\n")
    (path / "status").write_text(f"Name:\tgenerated\nVmRSS:\t{rss} kB\n")
    return path


def test_private_group_sums_only_live_members(monkeypatch, tmp_path):
    monkeypatch.setattr(account, "PROC", tmp_path)
    _process(tmp_path, 42, group=42, session=42, rss=100)
    _process(tmp_path, 43, group=42, session=42, rss=40)
    _process(tmp_path, 44, group=42, session=42, rss=20)
    _process(tmp_path, 45, group=42, session=42, rss=10, state="Z")
    _process(tmp_path, 46, group=42, session=60, rss=999)
    _process(tmp_path, 47, group=60, session=42, rss=999)
    assert account.group_rss(42) == (100, 160, 2)
    assert account.group_rss(60) is None


def test_incomplete_worker_visibility_is_not_reported_as_total_memory():
    worker_report = [{"actual": 2}]
    assert summarise_rss([(90, 150, 2)], worker_report)["sampled_tree_rss_kib"] is None
    assert summarise_rss([(90, 160, 3)], worker_report)["sampled_tree_rss_kib"] == 160
    assert summarise_rss([(90, 90, 0)], [])["sampled_tree_rss_kib"] == 90


def test_io_requires_complete_monotone_counters(monkeypatch, tmp_path):
    monkeypatch.setattr(account, "PROC", tmp_path)
    path = _process(tmp_path, 42, group=42, session=42, rss=1) / "io"
    path.write_text("rchar: 100\n")
    assert account.read_io(42) is None
    path.write_text("".join(f"{key}: 100\n" for key in account.IO_FIELDS))
    before = account.read_io(42)
    assert set(before) == account.IO_FIELDS
    after = {**before, "rchar": 200, "syscr": 101}
    delta = account.delta_io(before, after)
    assert (delta["rchar"], delta["syscr"], delta["write_bytes"]) == (100, 1, 0)
    assert account.delta_io(after, before) is None
    assert account.delta_io(before, None) is None
