"""An opening W1 accepts only the Draw sealed before the first live week."""
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_entry_portfolio import _original_draw
from tests.api.test_gen2_ordinary_template_package import EVENT, _create
from tests.api.test_gen2_ordinary_template_prior_publication import _pilot
from tests.api.test_gen2_ordinary_template_seed_execution import OPEN28, _exercise_seeded
from tests.api.test_gen2_ordinary_template_w1_draw import _closed, _players, _step

pytestmark = pytest.mark.pr_critical


def _opening():
    return _closed(_players(), version=7, effective=-2, play=1)


@pytest.mark.parametrize("version,play,effective", [(6, 1, -2), (7, 2, -1), (7, 1, -1)])
def test_wrong_draw_boundary_is_not_relabelled(version, play, effective):
    with pytest.raises(ValueError, match="OPENING_COMMITMENT_POSITION"):
        _pilot(_closed(version=version, play=play, effective=effective))


@pytest.mark.parametrize("draws", [{}, {EVENT: {"draw": {}}}])
def test_prestart_draw_must_exist(draws):
    spec, = _pilot(_opening()).editions
    rt = SimpleNamespace(summary={"facts": {"native_creation": {"prestart_draws": draws}}})
    with pytest.raises(G2IntegrityError, match="original Draw"):
        _original_draw(rt, spec)


def test_cold_adoption_preserves_exact_source_and_wc_date(tmp_path):
    request = _opening()
    career = _create(tmp_path, request, players=96)
    source = career.opening["prestart_draws"][EVENT]
    with career.serve() as tour:
        assert not tour.view()["state"]["editions"]
        schedule = _step(tour, "schedule")
    with career.serve() as tour:
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "adopt-draw"
        result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        saved = tour.save()
    assert result["entry"]["original_draw_fingerprint"] == schedule["prestart_draws"][EVENT]
    assert result["draw"] == source["draw"]
    assert source["draw"]["generated_by_command_id"] == "prestart-draw:" + EVENT
    assert due["command_id"] != source["draw"]["generated_by_command_id"]
    row, = saved["state"]["editions"]
    assert row["canonical_binding"]["draw_input"] == source["draw_input"]
    wc = result["initial_wild_card_authority"]
    assert wc["schema_version"] == "tournament_wild_card_authority.v4"
    authority = TournamentWildCardAuthority.model_validate_json(json.dumps(wc))
    assert authority.decision_week.ordinal == -1
    for changes in ({"schema_version": "tournament_wild_card_authority.v3"},
                    {"decision_week": {"season_index": 0, "week": 1}}):
        with pytest.raises(ValueError, match="WC_PRESTART_DATE_VERSION_MISMATCH"):
            TournamentWildCardAuthority.model_validate_json(json.dumps({**wc, **changes}))
    assert career.audit()["head"] == saved["saved_head_revision_id"]
    print("W52 cold adoption matches root Draw and exact WC date", flush=True)


def test_native_play_in_w1(tmp_path):
    cut = {}

    def enter(tour):
        schedule = _step(tour, "schedule")
        assert schedule["main_cutoff"][EVENT]["position"] == [-4, 2]
        cut.update(schedule["final_commitment_fields"][EVENT])
        assert cut["position"] == [-2, 2]
        assert schedule["prestart_draws"][EVENT]
        assert tour.view()["entry_portfolio"]["saved_slot"] is None

    inputs = _exercise_seeded(tmp_path, OPEN28, 2, _opening(), 96, enter,
                              notice_cuts=[[0, [EVENT]], [1, [EVENT]], [2, [EVENT]]])
    assert inputs["entry_field_fingerprint"] == cut["field_fingerprint"]
    assert inputs["ranking_snapshot_fingerprint"] == cut["ranking"]
    assert inputs["committed_by_command_id"] == "prestart-draw:" + EVENT
