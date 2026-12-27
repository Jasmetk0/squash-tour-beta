"""A Saved Q seed proposal cannot reuse a format revision with different content."""

import pytest

from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from beta_engine.experiment_gen2.ordinary_template_seed_review import _proposed_ref
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, PADDED, SMALL, _request, _second, _selection, _source, format_template,
)

pytestmark = pytest.mark.pr_critical


def _proposal(revision):
    return format_template(
        SMALL, revision=revision, qualification_seed_policy="template-count.v1", qualification_seeds=4,
    )


def test_saved_seed_proposal_respects_format_revision_pinned_in_another_season():
    first = _selection(_source(CLOCK, SMALL))
    later = _second(PADDED, season=1, week=3, format_template=format_template(PADDED, revision=2))
    request = _request(first, later)
    before = compile_native_template_package(request).source_fingerprint

    with pytest.raises(ValueError, match="NATIVE_COMPONENT_REVISION_CONFLICT"):
        _proposed_ref(request, first, _proposal(2))

    proposed = _proposal(3)
    ref = _proposed_ref(request, first, proposed)
    assert ref.template_revision == 3
    assert ref.template_fingerprint == proposed.fingerprint
    assert ref.edition_id == first.source.edition_id
    assert compile_native_template_package(request).source_fingerprint == before


def test_saved_seed_proposal_keeps_revision_numbers_local_to_template_id():
    first = _selection(_source(CLOCK, SMALL))
    other = format_template(PADDED, template_id="synthetic:other", revision=2)
    request = _request(first, _second(PADDED, season=1, week=3, format_template=other))
    assert len(compile_native_template_package(request).entities) == 2

    proposed = _proposal(2)
    assert _proposed_ref(request, first, proposed).template_fingerprint == proposed.fingerprint
