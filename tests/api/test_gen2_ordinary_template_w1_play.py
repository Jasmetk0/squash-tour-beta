"""An opening W1 accepts only the Draw sealed before the first live week."""
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_entry_portfolio import _original_draw
from tests.api.test_gen2_ordinary_template_package import EVENT, _create
from tests.api.test_gen2_ordinary_template_prior_publication import _pilot
from tests.api.test_gen2_ordinary_template_seed_execution import OPEN28, OPEN32, _exercise_seeded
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


def test_w1_direct_32_without_wc(tmp_path):
    request = _closed(_players(), version=7, effective=-2, play=1, shape=OPEN32,
                      with_wc=False, decisions=("retain",) * 44)
    cut = {}

    def enter(tour):
        schedule = _step(tour, "schedule")
        cut.update(schedule["final_commitment_fields"][EVENT])
        assert len(cut["selected_main"]) == 28
        assert len(cut["selected_qualification"]) == 16

    inputs = _exercise_seeded(tmp_path, OPEN32, 0, request, 96, enter,
                              notice_cuts=[[0, [EVENT]], [1, [EVENT]], [2, [EVENT]]])
    assert inputs["direct_main_player_ids"] == cut["selected_main"]
    assert inputs["qualification_player_ids"] == cut["selected_qualification"]
    assert inputs["entry_field_fingerprint"] == cut["field_fingerprint"]


def test_valid_draw_cannot_cross_run_or_edition_review():
    from beta_engine.experiment_gen2.native_creation import _prepare
    from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
    from tests.api.test_gen2_ordinary_template_package import CLOCK
    from tests.api.test_gen2_ordinary_template_prior_publication import _generation

    request = _opening()
    spec, = _pilot(request).editions
    root, facts = _prepare("Synthetic native W52", CLOCK, _generation(96), compile_native_template_package(request))
    rt = SimpleNamespace(summary={"facts": {"native_creation": facts}}, run_id=root.world.run_id,
                         branch_id=root.world.branch_id, cp=SimpleNamespace(
                             competition_root=SimpleNamespace(package_fingerprint=facts["package_fingerprint"])))
    source = _original_draw(rt, spec)
    assert source.draw_input.committed_by_command_id == "prestart-draw:" + EVENT
    with pytest.raises(G2IntegrityError, match="another source"):
        _original_draw(rt, spec.model_copy(update={"seed": spec.seed + 1}))
    rt.branch_id = "foreign"
    with pytest.raises(G2IntegrityError, match="another source"):
        _original_draw(rt, spec)
    raw = facts["prestart_draws"][EVENT]
    raw["draw"]["generated_by_command_id"] = "native-portfolio:draw:" + EVENT
    rt.branch_id = root.world.branch_id
    with pytest.raises(G2IntegrityError, match="original Draw|another source"):
        _original_draw(rt, spec)


def test_prior_draw_precedes_other_live_entry_and_survives_list_closure(tmp_path):
    from tests.api.test_gen2_native_entry_portfolio import finish_due
    from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
    from tests.api.test_gen2_ordinary_template_package import CLOCK, _play, _selection, _source

    req = _opening()
    early, = req.editions
    source = _source(CLOCK, OPEN28, event="synthetic-z", week=6)
    later = _selection(source, OPEN28, format_template=early.components.format_template)
    later = _with_notice(later.model_copy(update={"nominations": early.nominations}))
    mixed = req.model_copy(update={"editions": (early, later)})
    career = _create(tmp_path, mixed, players=96, entry_result="entry_portfolio_result.v2")
    original = career.opening["prestart_draws"][EVENT]
    with career.serve() as tour:
        before = tour.view()["entry_portfolio"]["edition_lists"][0]["applications"]
        schedule = _step(tour, "schedule")
        assert set(schedule["prestart_draws"]) == {EVENT}
        adopted = _step(tour, "adopt-draw")
        assert adopted["original_draw_fingerprint"] == schedule["prestart_draws"][EVENT]
        for _ in range(2):
            decision = _step(tour, "decide")
            assert not decision["portfolio_result"]["closed"]
            apps = decision["portfolio_result"]["applications"]
            assert any(a["edition_id"] == "synthetic-z" for a in apps)
            assert sum(a["edition_id"] == EVENT and a["status"] == "confirmed" for a in apps) == 43
            assert tour.view()["entry_portfolio"]["edition_lists"][0]["applications"] == before
        assert [len(r) for r in _play(tour, early.source.schedule.qualification)] == [8, 4]
        tour.step("transition", "enter-w2")
        tour.save()
        first, second = finish_due(tour, 2)
        closed, = first["portfolio_result"]["closed"]
        assert closed["edition_id"] == EVENT and closed["applications"] == 44
        assert not second["portfolio_result"]["closed"]
        assert all(a["edition_id"] != EVENT for a in second["portfolio_result"]["applications"])
        head = tour.view()["saved_head_revision_id"]
    with career.serve() as tour:
        view = tour.view()
        assert view["entry_portfolio"]["edition_lists"][0]["applications"] == before
        row, = view["state"]["editions"]
        assert row["canonical_binding"]["draw_input"] == original["draw_input"]
        assert view["entry_portfolio"]["edition_lists"][0]["draw_outcome"] == "drawn"
    assert career.audit()["head"] == head
    print("W52 prior Draw, W1 live decisions and Q12, W2 closed 44, cold and Replay preserved field")


def test_w1_cannot_fill_a_missing_qualifier_with_a_live_player():
    from beta_engine.experiment_gen2.native_creation import _prepare
    from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
    from tests.api.test_gen2_ordinary_template_package import CLOCK
    from tests.api.test_gen2_ordinary_template_prior_publication import _generation

    # 28 Main, 16 Q submissions and one explicit Q withdrawal.
    request = _closed(_players(), version=7, effective=-2, play=1, shape=OPEN32, with_wc=False)
    doc = compile_native_template_package(request)
    with pytest.raises(ValueError, match="OPENING_DRAW_INCOMPLETE"):
        _prepare("Synthetic native W52", CLOCK, _generation(96), doc)


def _pair(*, different_venues):
    ids = _players()
    req = _closed(ids, version=7, effective=-2, play=1)
    other, = _closed(ids, version=7, effective=-2, play=1, event="synthetic-z").editions
    if different_venues:
        profile = other.profile.model_copy(update={"site_id": "synthetic-other"})
        other = other.model_copy(update={"profile": profile})
        notice = other.opening_notice.model_copy(update={"selection_fingerprint": other.notice_target})
        other = other.model_copy(update={"opening_notice": notice})
    return req.model_copy(update={"editions": (*req.editions, other)})


def test_two_prior_draws_cannot_commit_same_players_at_incompatible_sites():
    from beta_engine.experiment_gen2.native_creation import _prepare
    from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
    from tests.api.test_gen2_ordinary_template_package import CLOCK
    from tests.api.test_gen2_ordinary_template_prior_publication import _generation

    doc = compile_native_template_package(_pair(different_venues=True))
    with pytest.raises(ValueError, match="Unresolved player commitments: .*share potential match slots"):
        _prepare("Synthetic native W52", CLOCK, _generation(96), doc)


def test_same_site_preserves_two_distinct_sources_and_existing_slot_review(tmp_path):
    career = _create(tmp_path, _pair(different_venues=False), players=96)
    sources = career.opening["prestart_draws"]
    with career.serve() as tour:
        schedule = _step(tour, "schedule")
        assert len(set(schedule["prestart_draws"].values())) == 2
        for eid in (EVENT, "synthetic-z"):
            adopted = _step(tour, "adopt-draw")
            assert adopted["edition_id"] == eid
            assert adopted["original_draw_fingerprint"] == schedule["prestart_draws"][eid]
            warning, = adopted["commitment_review"]
            assert warning["kind"] == "potential_schedule_overlap"
            assert warning["players_in_both_fields"] == 40
        head = tour.view()["saved_head_revision_id"]
    with career.serve() as tour:
        rows = tour.view()["state"]["editions"]
        assert len(rows) == 2
        for row in rows:
            inputs = row["canonical_binding"]["draw_input"]
            assert inputs == sources[inputs["event_id"]]["draw_input"]
    assert career.audit()["head"] == head
    print("W52 two prior Draws same venue, two warnings, cold read and Replay before play")
