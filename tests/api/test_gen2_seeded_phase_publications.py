"""Synthetic layered Q with four dated publications. No edition assignments."""
import json

import pytest

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_package import CLOCK, _entry, _request, _selection, _source, format_template
from tests.api.test_gen2_ordinary_template_seed_execution import _exercise_seeded
from tests.api.test_gen2_phase_publications import phase_request


def _layered(shape, *, revision=2):
    example = phase_request().editions[-1]
    fmt = format_template(shape, qualification_seed_policy="template-count.v2",
                          qualification_seeds=2*shape[3], revision=revision)
    item = _selection(_source(CLOCK, shape), shape, format_template=fmt,
                      timing_template=example.components.timing_template)
    return _request(item.model_copy(update={"phase_policy": example.phase_policy}))


@pytest.mark.pr_critical
def test_split_publications_compose_with_all_review_geometries():
    from scripts.atp_q16_review_scope import EXTENSION, SCOPE

    seen = set()
    for path in (SCOPE, EXTENSION):
        for row in json.loads(path.read_text(encoding="utf-8"))["components"]:
            main = row["main_entrants"]
            count = len(row["qualification_sections"])
            assert row["qualification_sections"] == [4]*count
            shape = (main, main-count, 0, count, 4, row["main_seed_count"], count, row["main_physical_capacity"], 4)
            request = _layered(shape)
            doc = compile_native_template_package(request)
            spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
            assert spec.schema_version == "native_entry_portfolio_edition.v13"
            assert spec.phase_policy == request.editions[0].phase_policy
            assert spec.qualification_seed_rule.seed_count == row["qualification_seed_count"]
            assert spec.qualification_seed_rule.format_fingerprint == request.editions[0].components.format_template.fingerprint
            assert spec.qualification_seed_rule.policy == row["policy"]
            with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
                verify_native_template_package(_layered(shape, revision=3), doc)
            seen.add(row["id"])
    assert len(seen) == 7


@pytest.mark.smoke
@pytest.mark.parametrize("main", [28, 32])
def test_live_split_publications_with_two_q_seed_layers(tmp_path, main):
    shape = (main, main-4, 0, 4, 4, 8, 4, 32, 4)
    request = _layered(shape)
    frozen = _exercise_seeded(tmp_path, shape, 0, request, 96, _entry)
    assert frozen["qualification_seed_count"] == 8
    assert len(frozen["direct_main_player_ids"]) == main-4


def _remaining():
    from scripts.atp_q16_review_scope import EXTENSION

    for row in json.loads(EXTENSION.read_text(encoding="utf-8"))["components"]:
        main = row["main_entrants"]
        if main == 96:
            continue  # exercised separately with a W/O review
        count = len(row["qualification_sections"])
        assert row["qualification_sections"] == [4] * count
        shape = (main, main-count, 0, count, 4, row["main_seed_count"], count, row["main_physical_capacity"], 4)
        yield pytest.param(shape, row["qualification_seed_count"], id=row["id"])


@pytest.mark.smoke
@pytest.mark.parametrize("shape,seeds", list(_remaining()))
def test_other_phase_geometry(tmp_path, shape, seeds):
    request = _layered(shape)
    frozen = _exercise_seeded(tmp_path, shape, 0, request, 3 * shape[0], _entry)
    assert frozen["schema_version"] == "tournament_draw_input_authority.v14"
    assert frozen["qualification_seed_count"] == seeds
    assert frozen["main_seed_count"] == shape[5]
    assert len(frozen["direct_main_player_ids"]) == shape[1]
