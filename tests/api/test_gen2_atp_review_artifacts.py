"""No data sources or approvals. Byte material belongs only to an explicit private export."""
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from beta_engine.experiment_gen2.template_review_artifacts import (
    native_template_review_bundle, references, verify_artifact_bytes,
)
from tests.api.test_gen2_ordinary_template_periods import _dated
from tests.api.test_gen2_ordinary_template_review import COMPILER, _fixture, _metadata
from tests.api.test_gen2_template_finals_policy import _mixed_metadata, _portfolio
from tests.support.atp_template_review_artifacts import _seasons, write_private


def _bundle(request, scope, reviews, compiler=COMPILER):
    return native_template_review_bundle(
        request, compile_native_template_package(request), scope=scope, reviews=reviews, compiler=compiler,
    )


@pytest.mark.pr_critical
@pytest.mark.parametrize("fixture,old", [(_fixture, _metadata), (_dated, _metadata), (_portfolio, _mixed_metadata)])
def test_shared_templates_and_edition_exceptions_recover_exact_bytes_without_changing_metadata(fixture, old):
    request, scope, reviews = fixture()
    metadata, artifacts = _bundle(request, scope, reviews)
    assert metadata == old(request, scope, reviews)
    refs = list(references(metadata))
    assert set(refs) == artifacts.keys() and len(refs) > len(artifacts)
    assert all(sha256(data).hexdigest() == key for key, data in artifacts.items())
    templates = {t["id"]: t for t in metadata["templates"]}
    by_id = {r.edition_id: r for r in reviews}
    for binding in metadata["bindings"]:
        review = by_id[binding["edition_id"]]
        components = templates[review.template_id]["components"]
        assert artifacts[components["compiler"]] == COMPILER
        assert artifacts[components["ranking"]] == canonical_bytes(review.ranking.model_dump(mode="json"))
        assert artifacts[binding["evidence_sha256"]] == review.evidence
        assert binding["exceptions"] == [e.metadata() for e in review.exceptions]
        for exception, source in zip(binding["exceptions"], review.exceptions, strict=True):
            assert artifacts[exception["change_sha256"]] == source.change
            assert artifacts[exception["evidence_sha256"]] == source.evidence
        material = json.loads(artifacts[binding["binding_sha256"]])
        if "reservation" in material:
            assert material["reservation"]["source_entity_id"] == review.edition_id
            assert material["eligible_feeders"]
            assert artifacts[templates[review.template_id]["template_sha256"]] == canonical_bytes(components)
        else:
            assert material["resolved"]["source_entity_id"] == review.edition_id
            selected = material["selection"]["components"]
            assert artifacts[components["format"]] == canonical_bytes(selected["format_template"])
            assert artifacts[components["award"]] == canonical_bytes(material.get("award_period", selected["award_template"]))


def test_private_material_keeps_binary_evidence_and_compiler_out_of_the_metadata(tmp_path):
    request, scope, reviews = _portfolio()
    assert len(reviews) == 4
    compiler, raw = b"\x00\xff\xfe\r\ncompiler", b"evidence\x00\x80\r\n"
    changed = (reviews[0].model_copy(update={"evidence": raw}), *reviews[1:])
    metadata, artifacts = _bundle(request, scope, changed, compiler)
    assert len(list(references(metadata))) == 26 and len(artifacts) == 22
    assert raw in artifacts.values() and compiler in artifacts.values()
    target = tmp_path / "synthetic"
    write_private(target, metadata, artifacts)
    assert json.loads((target / "reference.json").read_bytes()) == metadata
    assert {p.name: p.read_bytes() for p in (target / "artifacts").iterdir()} == artifacts
    if os.name == "posix":
        assert all(path.stat().st_mode & 0o077 == 0 for path in (target, *target.rglob("*")))
    with pytest.raises(FileExistsError):
        write_private(target, metadata, artifacts)
    with pytest.raises(ValueError, match="outside"):
        write_private(Path(__file__).parent / "private", metadata, artifacts)


@pytest.mark.parametrize("fixture", [_fixture, _dated])
def test_edition_lifetime_keeps_the_exact_inner_award_reference(fixture):
    request, scope, reviews = fixture()
    item, *others = request.editions
    profile = item.profile.model_copy(update={"result_validity_weeks": 7})
    changed = request.model_copy(update={"editions": (item.model_copy(update={"profile": profile}), *others)})
    revised = reviews[0].model_copy(update={"template_version": "v2"})
    updated = (revised, *reviews[1:])
    document, blobs = _bundle(changed, scope, updated)
    assert document == _metadata(changed, scope, updated)
    first, unchanged = document["templates"]
    wrapped = json.loads(blobs[first["components"]["award"]])
    assert wrapped == {"award": unchanged["components"]["award"], "result_validity_weeks": 7}
    assert first["components"]["ranking"] == unchanged["components"]["ranking"]


def test_missing_changed_or_unreferenced_material_cannot_create_a_partial_output(tmp_path):
    metadata, artifacts = _bundle(*_portfolio())
    assert len(artifacts) == 21 and len(list(references(metadata))) == 26
    first, second = metadata["templates"]
    key = first["components"]["calendar"]
    assert key == second["components"]["calendar"]
    extra = b"unreferenced"
    for altered in ({k: b for k, b in artifacts.items() if k != key}, {**artifacts, key: artifacts[key]+b" "},
                    {**artifacts, sha256(extra).hexdigest(): extra}, {**artifacts, key: "text"}):
        dest = tmp_path / "altered"
        with pytest.raises(ValueError, match="ARTIFACT"):
            write_private(dest, metadata, altered)
        assert not dest.exists()
    incomplete = {**first, "components": {k: v for k, v in first["components"].items() if k != "compiler"}}
    with pytest.raises(ValueError, match="COMPONENT"):
        verify_artifact_bytes({**metadata, "templates": [incomplete, second]}, artifacts)
    with pytest.raises(ValueError, match="CANDIDATE"):
        verify_artifact_bytes({**metadata, "bindings": [{"state": "blocked"}]}, artifacts)


def test_private_bundle_rejects_an_omitted_ordinary_feeder_in_the_independent_roster():
    request, scope, reviews = _portfolio()
    with pytest.raises(ValueError, match="REVIEW"):
        _bundle(request, scope.model_copy(update={"expected_editions": scope.expected_editions[1:]}), reviews[1:])


def test_opening_and_two_finals_selection_uses_all_ten_bindings_and_five_definitions():
    request, scope, reviews = _seasons()
    metadata, artifacts = _bundle(request, scope, reviews)
    assert metadata == _mixed_metadata(request, scope, reviews)
    assert len(metadata["bindings"]) == 10 and len(metadata["templates"]) == 5
    assert {b["edition_id"] for b in metadata["bindings"]} == {e.id for e in scope.expected_editions}
    material = [json.loads(artifacts[b["binding_sha256"]]) for b in metadata["bindings"]]
    assert [len(row["eligible_feeders"]) for row in material if "reservation" in row] == [4, 4]
    assert all("ranking_timeline" in row for row in material)
