"""Synthetic nominations use the two admission lists before the two seed lists."""
import pytest

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import ReservedPhasePortfolioEdition
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeNominationReview, NativeTemplateUnsupported, compile_native_template_package, verify_native_template_package,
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
def test_reserved_phase_rejects_empty_review_before_quota_checks():
    request = reserved(OPEN28, 2)
    item, = request.editions
    altered = item.model_copy(update={"nominations": NativeNominationReview()})
    with pytest.raises(NativeTemplateUnsupported, match="^PHASE_RANKING_NOMINATIONS_REQUIRED$"):
        compile_native_template_package(request.model_copy(update={"editions": (altered,)}))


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


@pytest.mark.pr_critical
def test_reserved_publication_binds_timing_week_and_draw_command(monkeypatch):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import ordinary_template_publication as publication

    request = reserved(OPEN28, 2)
    doc = compile_native_template_package(request)
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    spec, = pilot.editions
    week = spec.dates()["ranking_publication_week"]
    assert week is not None
    inputs = SimpleNamespace(committed_by_command_id="draw")
    source = publication._PublicationSource(
        pilot=pilot, spec=spec, binding=SimpleNamespace(draw_input=inputs),
        expected=week, entry_ranking=request.entry_ranking,
    )
    authority = SimpleNamespace(ranking_week=week)
    draw = object()
    monkeypatch.setattr(publication, "_publication_evidence", lambda rt, src: ("draw", draw, authority))

    def verify(timing=spec.phase_timing, opening=None):
        return publication._verify_publication(None, source, timing, opening)

    assert verify() == publication.VerifiedTemplateDraw(authority, draw)
    mismatch = "^SAVED_TEMPLATE_PHASE_MISMATCH$"
    with pytest.raises(ValueError, match=mismatch):
        verify(timing=None)
    with pytest.raises(ValueError, match=mismatch):
        verify(opening=False)
    authority.ranking_week = None
    with pytest.raises(ValueError, match=mismatch):
        verify()
    authority.ranking_week = week
    inputs.committed_by_command_id = "other"
    with pytest.raises(ValueError, match=mismatch):
        verify()
