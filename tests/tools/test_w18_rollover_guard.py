from tools.gen2_controlled_bench.auto_entry_w18_rollover import PIN, cases, only_editions


def test_pins_and_completed_edition_scope():
    assert PIN["revisions"] == 235
    assert len(PIN["sqlite_sha256"]) == len(PIN["root"]) == 64
    second = tuple(case for case in cases(24) if case.season_index == 1)
    completed = only_editions(second, 9) | only_editions(second, 16)
    assert len(completed) == 4
    assert not completed & only_editions(second, 52)
