"""Synthetic nominations use the two admission lists before the two seed lists."""
import pytest

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import ReservedPhasePortfolioEdition
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_package import CLOCK, _entry, _selection
from tests.api.test_gen2_ordinary_template_seed_execution import _exercise_seeded, _seeded
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN28, OPEN32
from tests.api.test_gen2_phase_publications import phase_request


def reserved(shape, q_slots):
    request = _seeded(shape, with_wc=True, count=2*shape[3], q_slots=q_slots)
    old, = request.editions
    example = phase_request().editions[-1]
    policy = example.phase_policy.model_copy(update={"schema_version": "phase_rankings.v2", "revision": 2})
    item = _selection(old.source, shape, format_template=old.components.format_template,
                      timing_template=example.components.timing_template)
    item = item.model_copy(update={"phase_policy": policy, "nominations": old.nominations})
    return request.model_copy(update={"editions": (item,)})


@pytest.mark.pr_critical
def test_reserved_phases_require_reviewed_places_and_a_new_source():
    request = reserved(OPEN28, 2)
    item, = request.editions
    policy = item.phase_policy
    document = compile_native_template_package(request)
    entity, = document.entities
    assert entity.entity_schema_version == 14
    spec, = _read_edition_document(document.entities, CLOCK, document.explicit_scope).editions
    assert isinstance(spec, ReservedPhasePortfolioEdition)
    assert spec.phase_policy == policy and spec.wild_card_slots == OPEN28[2]
    assert len(spec.initial_qualification_wild_cards.nominees) == 2

    def change(**values):
        return request.model_copy(update={"editions": (item.model_copy(update=values),)})

    old = policy.model_copy(update={"schema_version": "phase_rankings.v1"})
    with pytest.raises(ValueError, match="PHASE_RANKING_DIRECT_ONLY"):
        compile_native_template_package(change(phase_policy=old))
    with pytest.raises(ValueError, match="PHASE_RANKING_NOMINATIONS_REQUIRED"):
        compile_native_template_package(change(nominations=None))
    with pytest.raises(ValueError, match="PHASE_RANKING_CONCRETE_AVAILABILITY_REQUIRED"):
        compile_native_template_package(request.model_copy(update={"availability_policy": None}))
    for key, code in (("main", "NATIVE_MAIN_WC"), ("qualification", "NATIVE_Q_WC")):
        with pytest.raises(ValueError, match=code):
            compile_native_template_package(change(nominations=item.nominations.model_copy(update={key: None})))
    for version in (9, 12, 13):
        kind = f"native_entry_portfolio_edition.v{version}"
        downgraded = entity.model_copy(update={"entity_kind": kind, "entity_schema_version": version,
                                               "payload": dict(entity.payload, schema_version=kind)})
        with pytest.raises(ValueError):
            _read_edition_document((downgraded,), CLOCK, document.explicit_scope)
    # A different nominated reserve order must invalidate the package even at identical capacity.
    q = item.nominations.qualification
    alternate = q.model_copy(update={"reserve_order": (q.reserve_order[0]+1,)})
    other = change(nominations=item.nominations.model_copy(update={"qualification": alternate}))
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(other, document)


@pytest.mark.smoke
@pytest.mark.parametrize("shape,q_slots", [
    pytest.param(OPEN28, 2, id="main28"),
    pytest.param(OPEN32, 3, id="main32"),
    pytest.param((48, 38, 4, 6, 4, 16, 6, 64, 4), 2, id="main48"),
])
def test_two_frozen_wc_allocations_and_four_publications_play_to_completion(tmp_path, shape, q_slots):
    request = reserved(shape, q_slots)
    frozen = _exercise_seeded(tmp_path, shape, q_slots, request, max(96, 3 * shape[0]), _entry)
    main = set(frozen["wild_card_player_ids"])
    qualification = set(frozen["qualification_wild_card_player_ids"])
    assert len(main) == shape[2] and len(qualification) == q_slots
    assert len(frozen["direct_main_player_ids"]) == shape[1]
    assert not (main | set(frozen["direct_main_player_ids"])) & set(frozen["qualification_player_ids"])
    assert qualification <= set(frozen["qualification_player_ids"])
    assert frozen["wild_card_authority_fingerprint"] != frozen["qualification_wild_card_authority_fingerprint"]


@pytest.mark.smoke
@pytest.mark.parametrize("shape,q_slots,role", [
    pytest.param(OPEN28, 2, "qualification_entry", id="new28"),
    pytest.param(OPEN32, 3, "main_seed", id="new32"),
    pytest.param((48, 38, 4, 6, 4, 16, 6, 64, 4), 2, "qualification_seed", id="new48"),
    pytest.param((32, 23, 3, 6, 4, 8, 6, 32, 4), 3, "qualification_entry", id="m32"),
    pytest.param((48, 40, 4, 4, 4, 16, 4, 64, 4), 2, "main_entry", id="m48"),
    pytest.param((56, 45, 4, 7, 4, 16, 7, 64, 4), 4, "qualification_seed", id="m56"),
    pytest.param((96, 76, 8, 12, 4, 32, 12, 128, 4), 4, "main_seed", id="m96"),
])
def test_promotions_survive_four_dated_policies(tmp_path, shape, q_slots, role):
    from tests.api.test_gen2_publication_timeline import INITIAL, change, plan, period, timeline

    request = reserved(shape, q_slots)
    item, = request.editions
    policy = item.phase_policy.model_copy(update={"lucky_loser_reference": role, "revision": 3})
    request = request.model_copy(update={"editions": (item.model_copy(update={"phase_policy": policy}),)})
    first = item.source.schedule.qualification[0].week.ordinal - 4
    rules = plan(*(change(CLOCK, first+n, best) for n, best in enumerate((4, 1, 2), 1)))
    periods = [period(CLOCK, 0, first, INITIAL)] + [
        period(CLOCK, i, i, rule.ranking) for i, rule in enumerate(rules.changes, start=first+1)
    ]
    request = request.model_copy(update=dict(entry_ranking=timeline(*periods), ranking_timeline=rules))
    compile_native_template_package(request)
    for index in (1, 2, 3):
        wrong = periods.copy()
        wrong[index] = wrong[index].model_copy(update={"policy": INITIAL})
        with pytest.raises(ValueError, match="ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED"):
            compile_native_template_package(request.model_copy(update={"entry_ranking": timeline(*wrong)}))
    _exercise_seeded(tmp_path, shape, q_slots, request, max(112, shape[0] * 3), _entry)
