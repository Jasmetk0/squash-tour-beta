"""An explicitly short live Q field uses first-round BYEs without recruiting players."""
from collections import defaultdict
import json

import pytest

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from tests.api.test_gen2_live_entry_declines import (
    CLOCK, CONCRETE_AVAILABILITY, EVENTS, SHAPE, SMALL, _cluster, _confirm, _create, _cut, _editions,
    _generation, _next, _plan, _play, _prepare, _replay_from_root, _request, _selection, _source,
    compile_native_template_package, finish_due,
)
from tests.api.test_gen2_ordinary_template_best_n import _check_counted_results
from tests.api.test_gen2_ordinary_template_full_fields import _check_awards

POLICY = "initial-byes.v1"


def _enable(item):
    profile = item.profile.model_copy(update={"qualification_fill_policy": POLICY})
    return item.model_copy(update={"profile": profile})


def _partial(request):
    first, second, exact = request.editions
    return request.model_copy(update={"editions": (_enable(first), _enable(second), exact)})


@pytest.mark.pr_critical
def test_short_field_limits():
    request = _partial(_cluster({}))
    doc = compile_native_template_package(request)
    first, _, exact = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert "qualification_fill_policy" not in exact.model_dump_json()
    assert [n for n in range(34) if exact.qualification_seed_rule.accepts_field(n, 32)] == [32]
    rule = first.qualification_seed_rule
    assert [n for n in range(34) if rule.accepts_field(n, 32)] == list(range(17, 33))
    with pytest.raises(ValueError, match="Q_BYES_UNSUPPORTED_GEOMETRY"):
        rule.check_geometry(event_id=first.edition_id, sections=4, players=8, wild_cards=0)


@pytest.mark.pr_critical
def test_byes_require_an_explicit_supported_seed_source():
    item = _enable(_selection(_source(CLOCK, SMALL)))
    request = _request(item).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    with pytest.raises(ValueError, match="Q_BYES_TEMPLATE_SEED_RULE_REQUIRED"):
        compile_native_template_package(request)


@pytest.mark.pr_critical
@pytest.mark.parametrize("strip", [False, True])
def test_bye_policy_is_bound_to_the_source(strip):
    base = _cluster({}).editions[0]
    item = _selection(_source(CLOCK, SHAPE), SHAPE, format_template=base.components.format_template)
    request = _request(item).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    plain = compile_native_template_package(request)
    enabled = compile_native_template_package(request.model_copy(update={"editions": (_enable(item),)}))
    assert plain.source_fingerprint != enabled.source_fingerprint
    entities, original = (plain, enabled) if strip else (enabled, plain)
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        _prepare("Synthetic native W52", CLOCK, _generation(), original.model_copy(update={"entities": entities.entities}))


def _short_lists():
    population = 512
    world = _prepare("Synthetic native W52", CLOCK, _generation(population), None)[0].world
    roster = {p.player_id for p in world.players}
    mature = sorted(p.player_id for p in world.players if p.age_weeks_at_season_start >= 25*52)
    assert len(mature) >= 173
    lists = (mature[:59], mature[59:114], mature[114:173])
    retained = {eid: set(ids) for eid, ids in zip(EVENTS, lists, strict=True)}
    plans = {eid: _plan(tuple(sorted(roster - keep))) for eid, keep in retained.items()}
    return _partial(_cluster(plans)), retained, population


def _check_input(binding, players):
    raw = binding["draw_input"]
    assert set(raw["direct_main_player_ids"] + raw["qualification_player_ids"]) == players
    assert len(raw["direct_main_player_ids"]) == 28
    assert len(raw["qualification_seed_player_ids"]) == 8
    assert raw["qualification_seed_player_ids"] == raw["qualification_player_ids"][:8]
    frozen = TournamentDrawInputAuthority.model_validate_json(json.dumps(raw))
    sections = TournamentDrawAuthorityBuilder.build(draw_input=frozen, command_id="review").qualification_sections
    complete, remainder = divmod(60 - len(players), 4)
    assert sorted(len(s.bye_slot_indexes) for s in sections) == [complete]*(4-remainder) + [complete+1]*remainder
    for number, section in enumerate(sections, 1):
        seeds = {s.seed_number for s in section.slots if s.seed_number}
        assert len(seeds) == 2 and number in seeds and 4 < max(seeds) <= 8
        byes = {s.idealized_slot_number for s in section.slots if s.entrant_kind == "bye"}
        assert byes == set(range(9-len(section.bye_slot_indexes), 9))
    assert frozen.qualification_initial_byes == 60 - len(players)
    with pytest.raises(ValueError, match="Q_BYES_FROZEN_COUNT_MISMATCH"):
        changed = dict(raw, qualification_player_ids=raw["qualification_player_ids"][:-1])
        TournamentDrawInputAuthority.model_validate_json(json.dumps(changed))
    # The same incomplete field cannot be reinterpreted as a full-field v14.
    exact = dict(raw["qualification_seed_rule"])
    assert exact.pop("qualification_fill_policy") == POLICY
    legacy = dict(raw, qualification_seed_rule=exact)
    with pytest.raises(ValueError, match="Q_BYES_POLICY_REQUIRED"):
        TournamentDrawInputAuthority.model_validate_json(json.dumps(legacy))
    legacy.pop("qualification_initial_byes")
    with pytest.raises(ValueError, match="Q_SEED_FULL_RANKED_FIELD_REQUIRED"):
        TournamentDrawInputAuthority.model_validate_json(json.dumps(legacy))


def _draw(tour, retained):
    final = finish_due(tour, 6)[-1]
    assert not final["cutoff_attention"]
    seats = {}
    for eid, field in final["final_commitment_fields"].items():
        # A player on the synthetic list may still be ineligible or uninterested.
        seats[eid] = set(field["selected_main"] + field["selected_qualification"])
        assert seats[eid] <= retained[eid] and 44 < len(seats[eid]) < 60
    assert [len(seats[eid]) for eid in EVENTS] == [59, 55, 59]
    print("W6 real commitments", [len(seats[eid]) for eid in EVENTS], flush=True)
    _next(tour, 7)
    finish_due(tour, 7)
    _next(tour, 8)
    draws = finish_due(tour, 8)
    assert {d["edition_id"]: d["outcome"] for d in draws} == {
        EVENTS[0]: "drawn", EVENTS[1]: "drawn", EVENTS[2]: "insufficient_applications",
    }
    editions = _editions(tour.view())
    assert EVENTS[2] not in editions
    bindings = {eid: editions[eid]["canonical_binding"] for eid in EVENTS[:2]}
    for eid, binding in bindings.items():
        _check_input(binding, seats[eid])
    return bindings


def _check_partial_field(view, eid, binding, checked):
    raw = binding["draw_input"]
    admitted = set(raw["direct_main_player_ids"] + raw["qualification_player_ids"])
    evidence = view["edition_evidence"][eid]
    matches = evidence["matches"]
    assert len(matches) == len(admitted)-1 and all(m["rally_count"] > 0 for m in matches)
    assert admitted == {m[k] for m in matches for k in ("player_a_id", "player_b_id")}
    checked.update(m["match_id"] for m in matches)
    assert len(evidence["results"]) == len(admitted)
    assert {r["player_id"] for r in evidence["results"]} == admitted
    return evidence


def _check_partial_ranking(view, ranking, awards, bindings):
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    assert {row["player_id"] for row in ranking["rows"] if row["points"] > 0} == awards.keys() - retired
    _, counted = _check_counted_results(ranking, awards, CLOCK)
    assert counted == set(bindings)


def _check_partial_publication(view, bindings, played):
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": 0, "week": 11}
    assert (ranking["policy"]["policy_id"], ranking["policy"]["best_n"]) == ("native-tour.initial.v1", 15)
    awards = defaultdict(list)
    checked = set()
    for eid, binding in bindings.items():
        evidence = _check_partial_field(view, eid, binding, checked)
        for row in evidence["results"]:
            score = row["main_points"] + row["qualification_points"]
            assert score > 0
            awards[row["player_id"]].append((score, 10, eid))
    assert checked == played
    _check_partial_ranking(view, ranking, awards, bindings)


def _verify(view, bindings, q, main):
    all_ids = {mid for group in q + main for mid in group}
    sizes = {eid: len(b["draw_input"]["qualification_player_ids"]) for eid, b in bindings.items()}
    assert len(all_ids) == 112 == sum(27 + n for n in sizes.values())
    rallies = 0
    for eid, size in sizes.items():
        shortfall = 32 - size
        evidence = view["edition_evidence"][eid]
        matches = evidence["matches"]
        ids = {m["match_id"] for m in matches}
        assert len(matches) == len(ids) == 59 - shortfall
        rounds = [ids.intersection(group) for group in q + main]
        assert list(map(len, rounds)) == [16-shortfall, 8, 4, 16, 8, 4, 2, 1]
        _check_awards(bindings[eid], rounds[:3], rounds[3:], matches, evidence["results"])
        rallies += sum(m["rally_count"] for m in matches)
    _check_partial_publication(view, bindings, all_ids)
    print("W11 Q fields", sizes, len(all_ids), "matches", rallies, "rallies", flush=True)


@pytest.mark.smoke
def test_initial_byes_from_commitment_through_root_replay(tmp_path):
    request, retained, population = _short_lists()
    career = _create(tmp_path, request, players=population, entry_result="entry_portfolio_result.v2")
    members = career.opening["edition_package"]["editions"]
    assert [m.get("qualification_fill_policy") for m in members] == [POLICY, POLICY, None]
    schedule = request.editions[0].source.schedule
    with career.serve() as tour:
        cut = _cut(tour, retained)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == cut["tour_fingerprint"]
        bindings = _draw(tour, retained)
        _next(tour, 9)
        finish_due(tour, 9)
        q = _play(tour, schedule.qualification)
        between = _next(tour, 10)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == between["tour_fingerprint"]
        finish_due(tour, 10)
        main = _play(tour, schedule.main)
        for eid in reversed(EVENTS[:2]):
            _confirm(tour, eid)
        view = _next(tour, 11)
    _verify(view, bindings, q, main)
    _replay_from_root(career, view)
