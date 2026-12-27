"""Private W52 rollover probe. New synthetic selection, never a dense campaign checkpoint."""
from collections import defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_best_n import _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import _before_rollover
from tests.api.test_gen2_rolling_w52_publications import BRIDGE, FIRST
from tests.support.dense_w52 import campaign
from tests.support.dense_w52_play import (
    _check_choices, _read_publication, _reports, _segment_evidence, open_dense,
)
from tests.support.ordinary_template_season_runner import _planned_slot_counts

# One-based weeks opened. W52 opens with the three W51 qualifiers played, before Main.
BOUNDS = (3, 8, 39, 47, 51, 52, 53, 54, 55, 58)
EXPECTED = {1: 40, 2: 58, 6: 28, 7: 31, 47: 112, 48: 127, 49: 21, 50: 55,
            51: 68, 52: 85, 56: 28, 57: 31}


def selection():
    early, full, players = campaign()
    keep = tuple(item for item in full.editions if item.source.edition_id in FIRST
                 or item.source.edition_id == BRIDGE or item.source.schedule.qualification[0].week.ordinal >= 46)
    request = full.model_copy(update={"editions": keep})
    assert len(keep) == 9 and players == 384
    cross, = [item for item in keep if item.source.schedule.qualification[0].week.season_index == 1]
    assert request.publication_for(cross).ordinal == 51
    document = compile_native_template_package(request)
    specs = _read_edition_document(document.entities, request.calendar, document.explicit_scope).editions
    slots = _planned_slot_counts(specs, ())
    planned = {week: sum(n for _, n in entries) for week, entries in slots.items()}
    assert planned == EXPECTED
    assert sum(spec.shape.population - 1 for spec in specs) == sum(planned.values()) == 684
    print("ATP_ROLLOVER selection", document.source_fingerprint, "matches", sum(planned.values()), flush=True)
    return early, request, players, cross.source.edition_id


def _check_history(target, history, proof, counted):
    assert history.items() <= proof.items(), "closed history changed"
    assert FIRST.keys() <= proof.keys() and BRIDGE in proof
    expected = set(proof)
    if target >= 55:  # Both W2 results were published at W3. W55 is exactly 52 weeks later.
        expected.difference_update(FIRST)
    assert counted == expected, "wrong ranking expiry or missing active edition"
    history.update(proof)


def _check_phases(tables, close, ranking, raw):
    assert set(tables) == {52, 53, 54, 55}
    assert close == ranking == tables[52], "Main cutoff changed across rollover"
    entry = canonical_hash({"main": tables[52], "qualification": tables[53]})
    composite = canonical_hash({"entry": entry, "main_seed": tables[54], "qualification_seed": tables[55]})
    assert raw["ranking_snapshot_fingerprint"] == composite, "Draw used different phase publications"


def _check_final_week_ids(records, weeks):
    for week in (51, 52):
        matches = records[week]["matches"]
        assert len(matches) == EXPECTED[week]
        assert set(matches) == weeks[week], "qualifying and Main histories differ from the played weeks"


def _inspect(career, request, saved, target, completed, history, tables, records):
    proof = {}
    weeks = defaultdict(set) if target == 53 else None
    result = _read_publication(
        career, request.editions, saved, target, completed, proof, match_weeks=weeks,
    )
    if weeks is not None:
        _check_final_week_ids(records, weeks)
    assert result.cut == 0  # Nine events cannot exercise a Best 15 cut.
    _check_history(target, history, proof, result.counted)
    if 52 <= target <= 55:
        snapshot = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(result.ranking))
        assert (snapshot.run_id, snapshot.branch_id) == (career.run, career.source)
        if target > 52:
            assert snapshot.previous_fingerprint == tables[target-1], "publication chain changed"
        tables[target] = snapshot.fingerprint
    print("ATP_ROLLOVER publication", target, "completed matches", len(completed),
          "rallies", result.rallies, flush=True)


def _verify_boundary(cross, records, tables):
    # The two original admission weeks ran in different processes.
    prior = _before_rollover({
        "prior_season_main_applications": records[51]["prior_season_main_applications"],
        "prior_season_refs": records[52]["prior_season_refs"],
    }, cross)
    drawn, = [row for row in records.values() if cross in row["draw_receipts"]]
    binding = drawn["draw_receipts"][cross]["binding"]
    _check_phases(tables, prior, drawn["draw_rankings"][cross], binding["draw_input"])


def run(folder):
    if not __debug__:
        raise RuntimeError("Enable assertions for the ATP rollover probe")
    early, request, players, cross = selection()
    career, saved, ids = open_dense(folder, early, request, players)
    decisions = defaultdict(list)
    history, tables, records = {}, {}, {}
    head = saved["saved_head_revision_id"]
    for start, end, saved in _reports(career, request, BOUNDS, head, False):
        _segment_evidence(saved, ids, EXPECTED, end, decisions)
        _check_choices(request, decisions, end)
        if start >= 51:
            records[start] = saved
        if end >= 47:
            # At W52 only, 68 qualifying matches have no published result yet.
            completed = ids.difference(saved["matches"]) if end == 52 else ids
            _inspect(career, request, saved, end, completed, history, tables, records)
        print("ATP_ROLLOVER opened", end, "played", len(ids), flush=True)
    _verify_boundary(cross, records, tables)
    assert len(history) == 9 and len(ids) == 684
    _replay_from_root(career, saved, timeout=3600)
    print("ATP_ROLLOVER verified through S2 W6 including Replay", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="atp-rollover-") as directory:
        run(Path(directory))
