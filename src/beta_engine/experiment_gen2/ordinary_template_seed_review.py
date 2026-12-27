"""Read-only qualification seed evidence for a new template revision."""
from dataclasses import dataclass

from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    OrdinaryKnockoutTemplate, QualificationTemplateSeedPlan, project_full_field_qualification_seed_plan,
)
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeTemplatePackage, reviewed_revision_fingerprint,
)
from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw


@dataclass(frozen=True, slots=True)
class SavedQualificationSeedComparison:
    """Same authenticated field and publication for both seed placement plans."""

    source_plan_fingerprint: str
    ranking_snapshot_fingerprint: str
    qualification_wc_authority_fingerprint: str | None
    baseline: QualificationTemplateSeedPlan
    proposed: QualificationTemplateSeedPlan


def _check_seed_revision(current, proposed):
    if proposed.template_id != current.template_id or proposed.revision <= current.revision:
        raise ValueError("SAVED_Q_SEED_NEW_REVISION_REQUIRED")
    excluded = {"revision", "qualification_seed_policy", "qualification_seeds"}
    if current.model_dump(exclude=excluded) != proposed.model_dump(exclude=excluded):
        raise ValueError("SAVED_Q_SEED_OTHER_FORMAT_CHANGE")
    if (current.qualification_seed_policy != "master-classic.v1"
            or proposed.qualification_seed_policy != "template-count.v1"
            or proposed.qualification_seeds == current.qualification_seeds):
        raise ValueError("SAVED_Q_SEED_REQUIRES_DIFFERENT_AUTHORED_COUNT")


def _proposed_ref(request, item, proposed):
    current = item.components.format_template
    _check_seed_revision(current, proposed)
    if len(current.qualification_sections) < 2:
        raise ValueError("SAVED_Q_SEED_REQUIRES_MULTIPLE_SECTIONS")
    fingerprint = reviewed_revision_fingerprint(request, proposed)
    return item.binding.format_ref.model_copy(update={
        "template_revision": proposed.revision, "template_fingerprint": fingerprint,
    })


def _positions(plan):
    return {(r.section_ordinal, r.slot_index, r.seed_number, r.player_id) for r in plan.placements}


def _verify_baseline(baseline, draw):
    native = {
        (section, slot.slot_index, slot.seed_number, slot.player_id)
        for section, bracket in enumerate(draw.qualification_sections, 1)
        for slot in bracket.slots if slot.seed_number is not None
    }
    if _positions(baseline) != native:
        raise ValueError("SAVED_Q_SEED_BASELINE_MISMATCH")


def compare_saved_qualification_seed_revision(
    runtime, request: NativeTemplatePackage, observed: NativeCanonicalDrawBinding, *,
    proposed: OrdinaryKnockoutTemplate, ranking_policy_sha256: str,
) -> SavedQualificationSeedComparison:
    """Compare a seed-only revision against a full binary initial Saved Draw.

    Authenticate the owned Draw, Q Wild Cards, selection and exact publication
    first. Keep both seed plans as projections. This creates no draw authority.
    """
    if runtime.pending or runtime.sink.pending or runtime.store.db.in_transaction:
        raise ValueError("SAVED_Q_SEED_REQUIRES_CLEAN_HEAD")
    runtime._check_head()
    saved_position = runtime.head_id, runtime.head_root
    binding = NativeCanonicalDrawBinding.model_validate_json(observed.model_dump_json())
    inputs = binding.draw_input
    wc = inputs.qualification_wild_card_authority_fingerprint
    if inputs.schema_version not in {"tournament_draw_input_authority.v3", "tournament_draw_input_authority.v13"}:
        raise ValueError("SAVED_Q_SEED_REQUIRES_INITIAL_BINARY_DRAW")
    verified = verify_saved_template_draw(
        runtime, request, binding, ranking_policy_sha256=ranking_policy_sha256,
    )
    item = next(e for e in request.editions if e.source.edition_id == inputs.event_id)
    proposed = OrdinaryKnockoutTemplate.model_validate_json(proposed.model_dump_json())
    proposed_ref = _proposed_ref(request, item, proposed)
    plan_inputs = {"ranked_qualification_player_ids": inputs.qualification_player_ids, "draw_seed": inputs.draw_seed}
    baseline = project_full_field_qualification_seed_plan(
        template=item.components.format_template, edition=item.binding.format_ref, **plan_inputs,
    )
    _verify_baseline(baseline, verified.draw)
    candidate = project_full_field_qualification_seed_plan(template=proposed, edition=proposed_ref, **plan_inputs)
    runtime._check_head()
    if saved_position != (runtime.head_id, runtime.head_root):
        raise ValueError("SAVED_Q_SEED_HEAD_CHANGED")
    return SavedQualificationSeedComparison(
        source_plan_fingerprint=binding.source_plan_fingerprint,
        ranking_snapshot_fingerprint=verified.publication.ranking_snapshot_fingerprint,
        qualification_wc_authority_fingerprint=wc, baseline=baseline, proposed=candidate,
    )
