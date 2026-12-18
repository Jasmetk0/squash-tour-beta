from tools.gen2_controlled_bench import warm_retention_probe as probe


def test_selected_summary_is_bounded_and_does_not_emit_values(monkeypatch):
    monkeypatch.setattr(probe, "CAP", 2)
    rows = {"first": (object(), "private A"), "second": (object(), "private B"), "third": (object(), "never read")}
    selected = probe.container(rows, lambda row: row[1])
    assert selected == {"total_elements": 3, "elements_sampled": 2,
                        "known_shallow_python_bytes": sum(map(probe.sys.getsizeof, ("private A", "private B")))}


def test_proc_fields_only_copies_named_scalars(tmp_path):
    sample = tmp_path / "status"
    sample.write_text("Name: private\nVmRSS: 312 kB\nVmHWM: 576 kB\n")
    assert probe.proc_fields(sample, {"VmRSS"}) == {"VmRSS": 312}
    assert probe.proc_fields(tmp_path / "missing", {"VmRSS"}) == {}
