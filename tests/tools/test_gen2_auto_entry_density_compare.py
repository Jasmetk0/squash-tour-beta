import json

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_entry_portfolio import (
    CONCRETE_AVAILABILITY, SCOPE, EntryPortfolio, PortfolioEdition,
)
from tests.support.gen2_native import NativeScenario
from tools.gen2_controlled_bench.auto_entry_density_compare import TARGET_WEEK, cases


def test_density_uses_unchanged_control_edition_descriptors_and_valid_product_slots():
    basic = cases(8)
    dense = cases(16)
    assert len(set(basic)) == 8 and len(set(dense)) == 16 and set(basic) < set(dense)
    assert max(c.play_week for c in dense) == TARGET_WEEK - 1
    assert sum(sum(c.rounds) for c in basic) == 60
    assert sum(sum(c.rounds) for c in dense) == 120
    assert any(a.play_week == b.main_open for a in dense for b in dense if a != b)
    clock = RunCalendar.from_metadata(NativeScenario().calendar)
    editions = []
    for case in dense:
        shape = case.product_spec(clock).model_dump(mode="json")
        shape.update(schema_version=SCOPE, decision_slots_per_week=2, site_id="generated-common-site",
                     availability_policy=CONCRETE_AVAILABILITY)
        editions.append(PortfolioEdition.model_validate_json(json.dumps(shape)))
    assert len(EntryPortfolio(tuple(editions)).editions) == 16


def test_pair_uses_fresh_modules_and_reports_only_both_verified_arms(tmp_path, monkeypatch):
    from pathlib import Path
    from tools.gen2_controlled_bench import auto_entry_density_compare as witness

    visits = []

    def run(argv, **_kwargs):
        assert argv[3] == witness.__name__
        count = int(argv[5])
        visits.append(count)
        stages = [
            dict(stage="workspace_generated", source="same-product"),
            dict(stage="w24_exact_cold", head=f"verified-{count}"),
            dict(stage="anchor_free_replay", audit=dict(anchor="not-used", head=f"verified-{count}")),
            dict(stage="finished", elapsed_s=count * 2, child_cpu_s=0, sampled_tree_peak_rss_kib=0,
                 sampled_peak_sqlite_bytes=0, sampled_peak_wal_bytes=0),
        ]
        Path(argv[-1]).write_text("".join(json.dumps(row) + "\n" for row in stages))

    monkeypatch.setattr(witness.subprocess, "run", run)
    pair_dir = tmp_path / "pair"
    witness.compare(pair_dir, (16, 8))
    report = json.loads((pair_dir / "comparison.json").read_text())
    assert visits == [16, 8]
    assert report["dense_divided_by_control"] == {"elapsed_s": 2.0}
