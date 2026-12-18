from tools.gen2_controlled_bench.auto_entry_second_year_continuation import second_year_records


def test_rehydrate_only_second_year_receipts():
    def entry(week):
        return {"request": {"command": {"action": "resolve-live-entry"}},
                "result": {"entry": {"week": week}}}

    def row(action, cid):
        return {"request": {"command": {"action": action}}, "command_id": cid}

    old = row("confirm-result", "portfolio-publish-synthetic-two-seasons-1-09-0")
    rollover = row("season-transition", "two-completed-seasons-close-s1")
    confirmed = row("confirm-result", "portfolio-publish-synthetic-two-seasons-2-09-0")
    played = row("next-slot", "portfolio-play-s2-w9-slot-5")
    advance = row("transition", "portfolio-transition-after-s2-w9")
    first, second = ({"target_week": {"season_index": i}} for i in (0, 1))
    assert second_year_records([entry(51), old, rollover, entry(52), played, confirmed, advance],
                               [first, second]) == ([entry(52), played, confirmed, advance], [second])
