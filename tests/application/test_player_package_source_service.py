"""Real SQLite contracts for global Player source staging and publication.

These tests exercise the production source service and SQLAlchemy persistence,
not a mocked API and not the Run materialization path.
"""

from __future__ import annotations

import csv
import io
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from beta_engine.application.player_package_source_service import (
    PlayerPackageSourceError,
    PlayerPackageSourceService,
)
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.infrastructure.db.player_package_sources import (
    PlayerPackagePublicationReceiptModel,
    PlayerPackageSourceVersionModel,
    PlayerPackageStageModel,
    PlayerPackageStageRevisionModel,
    initialize_player_package_source_schema,
)


def source_document():
    path = (
        Path(__file__).resolve().parents[2] / "docs" / "player-package" / "examples"
        / "synthetic-player-package-v1.proposed.json"
    )
    document = json.loads(path.read_text(encoding="utf-8"))
    document["provenance"]["contract_status"] = "synthetic_test_fixture"
    return document


def service_at(path):
    engine = create_engine(f"sqlite:///{path}")
    initialize_player_package_source_schema(engine)
    repository = SimpleNamespace(
        _engine=engine, _session_factory=sessionmaker(bind=engine, expire_on_commit=False)
    )
    return PlayerPackageSourceService(repository)


def counts(service):
    with service.repository._session_factory() as session:
        return tuple(
            session.scalar(select(func.count()).select_from(model))
            for model in (
                PlayerPackageStageModel, PlayerPackageStageRevisionModel,
                PlayerPackageSourceVersionModel, PlayerPackagePublicationReceiptModel,
            )
        )


def publish(service, stage_id, command_id="publish", selected=None, allow_drafts=False):
    preview = service.preview_stage(stage_id, selected, allow_drafts)
    return service.publish_stage(
        stage_id, preview["revision"], preview["preview_fingerprint"],
        preview["selected_entity_ids"], command_id, allow_drafts,
    )


@pytest.mark.pr_critical
def test_preview_is_read_only_publication_and_reopen_preserve_source(tmp_path):
    path = tmp_path / "source.db"
    service = service_at(path)
    original = source_document()
    stage = service.create_stage(original, "json")
    before = counts(service)
    first = service.preview_stage(stage["stage_id"])
    second = service.preview_stage(stage["stage_id"])
    assert first == second and first["can_publish"]
    assert before == counts(service) == (1, 1, 0, 0)
    result = publish(service, stage["stage_id"])
    assert result["created"] is True
    assert counts(service) == (1, 1, 1, 1)
    frozen = CanonicalPackageDocument.model_validate(original)
    assert result["source_fingerprint"] == frozen.source_fingerprint
    assert result["document"] == frozen.model_dump(mode="json")
    # Returned dictionaries do not own mutable database contents.
    result["document"]["entities"][0]["payload"]["given_name"] = "Changed locally"
    reopened = service_at(path)
    restored = reopened.get_version(original["package_id"], 1)
    assert restored["document"] == frozen.model_dump(mode="json")
    assert reopened.get_stage(stage["stage_id"]) == stage


@pytest.mark.pr_critical
def test_partial_valid_rows_publish_without_losing_repairable_rows(tmp_path):
    service = service_at(tmp_path / "partial.db")
    original = source_document()
    broken = deepcopy(original)
    broken["entities"][1]["payload"]["baseline"]["attributes"][0][1] = 201
    stage = service.create_stage(broken, "json")
    assert not service.preview_stage(stage["stage_id"])["can_publish"]
    first_id = broken["entities"][0]["source_entity_id"]
    result = publish(service, stage["stage_id"], selected=[first_id])
    assert len(result["document"]["entities"]) == 1
    assert service.get_stage(stage["stage_id"])["document"] == broken

    repaired = deepcopy(original)
    repaired["source_version"] = 2
    repaired["parent_source_fingerprint"] = result["source_fingerprint"]
    changed = service.revise_stage(stage["stage_id"], 1, document=repaired)
    second_id = original["entities"][1]["source_entity_id"]
    result2 = publish(
        service, stage["stage_id"], "publish-repaired", selected=[second_id]
    )
    assert changed["revision"] == 2
    assert len(result2["document"]["entities"]) == 1
    assert result2["document"]["entities"][0]["source_entity_id"] == second_id
    assert service.get_version(original["package_id"], 1)["document"] == result["document"]
    assert [v["source_version"] for v in service.list_versions(original["package_id"])] == [1, 2]


@pytest.mark.pr_critical
def test_duplicate_identity_group_does_not_block_independent_selected_player(tmp_path):
    service = service_at(tmp_path / "duplicates.db")
    document = source_document()
    document["entities"][1]["source_entity_id"] = document["entities"][0]["source_entity_id"]
    independent = deepcopy(document["entities"][0])
    independent["source_entity_id"] = "independent"
    document["entities"].append(independent)
    stage = service.create_stage(document, "json")
    preview = service.preview_stage(stage["stage_id"])
    assert not preview["can_publish"]
    assert all(
        any(issue["code"] == "duplicate_source_identity" for issue in row["issues"])
        for row in preview["rows"][:2]
    )
    result = publish(service, stage["stage_id"], selected=["independent"])
    assert [e["source_entity_id"] for e in result["document"]["entities"]] == ["independent"]


@pytest.mark.pr_critical
def test_stale_stage_and_stale_selection_cannot_publish(tmp_path):
    service = service_at(tmp_path / "stale.db")
    document = source_document()
    stage = service.create_stage(document, "json")
    preview = service.preview_stage(stage["stage_id"])
    with pytest.raises(PlayerPackageSourceError, match="Selection"):
        service.publish_stage(
            stage["stage_id"], 1, preview["preview_fingerprint"],
            [document["entities"][0]["source_entity_id"]], "different-selection",
        )
    edited = deepcopy(document)
    edited["entities"][0]["payload"]["nickname"] = "Edited"
    service.revise_stage(stage["stage_id"], 1, document=edited)
    with pytest.raises(PlayerPackageSourceError, match="Staging changed"):
        service.publish_stage(
            stage["stage_id"], 1, preview["preview_fingerprint"],
            preview["selected_entity_ids"], "stale",
        )
    with pytest.raises(PlayerPackageSourceError, match="Staging changed"):
        service.revise_stage(stage["stage_id"], 1, document=document)
    assert counts(service) == (1, 2, 0, 0)


@pytest.mark.pr_critical
def test_stale_registry_and_same_version_divergence_fail_closed(tmp_path):
    service = service_at(tmp_path / "registry.db")
    document = source_document()
    first = service.create_stage(document, "json")
    competing = deepcopy(document)
    competing["entities"][0]["payload"]["nickname"] = "Different version-one contents"
    second = service.create_stage(competing, "json")
    stale = service.preview_stage(second["stage_id"])
    publish(service, first["stage_id"])
    with pytest.raises(PlayerPackageSourceError, match="source history"):
        service.publish_stage(
            second["stage_id"], 1, stale["preview_fingerprint"],
            stale["selected_entity_ids"], "stale-registry",
        )
    preview = service.preview_stage(second["stage_id"])
    assert not preview["can_publish"]
    assert any(issue["code"] == "source_version_divergence" for issue in preview["issues"])
    assert service.get_version(document["package_id"])["document"]["entities"] == (
        CanonicalPackageDocument.model_validate(document).model_dump(mode="json")["entities"]
    )


@pytest.mark.pr_critical
def test_exact_retry_returns_original_receipt_after_later_stage_and_source_changes(tmp_path):
    service = service_at(tmp_path / "retry.db")
    document = source_document()
    stage = service.create_stage(document, "json")
    preview = service.preview_stage(stage["stage_id"])
    args = (
        stage["stage_id"], 1, preview["preview_fingerprint"],
        preview["selected_entity_ids"], "same-command",
    )
    original = service.publish_stage(*args)
    newer = deepcopy(document)
    newer["source_version"] = 2
    newer["parent_source_fingerprint"] = original["source_fingerprint"]
    newer["entities"][0]["payload"]["nickname"] = "New source"
    service.revise_stage(stage["stage_id"], 1, document=newer)
    publish(service, stage["stage_id"], "second-command")
    assert service.publish_stage(*args) == original
    with pytest.raises(PlayerPackageSourceError, match="different request"):
        service.publish_stage(*args[:-1], "same-command", allow_drafts=True)
    assert counts(service) == (1, 2, 2, 2)


@pytest.mark.pr_critical
def test_new_source_versions_require_exact_ancestry_and_never_delete_old_versions(tmp_path):
    service = service_at(tmp_path / "ancestry.db")
    document = source_document()
    first = service.create_stage(document, "json")
    result = publish(service, first["stage_id"])
    for version, parent in ((3, result["source_fingerprint"]), (2, "f" * 64)):
        edited = deepcopy(document)
        edited["source_version"] = version
        edited["parent_source_fingerprint"] = parent
        stage = service.create_stage(edited, "json")
        preview = service.preview_stage(stage["stage_id"])
        assert not preview["can_publish"]
        assert any(issue["code"] == "source_ancestry_conflict" for issue in preview["issues"])
    assert len(service.list_versions(document["package_id"])) == 1
    assert service.get_version(document["package_id"], 1)["source_fingerprint"] == result["source_fingerprint"]


@pytest.mark.pr_critical
def test_draft_definition_requires_explicit_consent_and_cannot_waive_invalid_values(tmp_path):
    service = service_at(tmp_path / "draft.db")
    document = source_document()
    del document["entities"][0]["payload"]["given_name"]
    stage = service.create_stage(document, "json")
    preview = service.preview_stage(stage["stage_id"])
    assert preview["rows"][0]["status"] == "draft"
    assert not preview["can_publish"]
    result = publish(service, stage["stage_id"], allow_drafts=True)
    assert "given_name" not in result["document"]["entities"][0]["payload"]
    invalid = deepcopy(document)
    invalid["source_version"] = 2
    invalid["parent_source_fingerprint"] = result["source_fingerprint"]
    invalid["entities"][0]["payload"]["height_cm"] = -1
    stage2 = service.create_stage(invalid, "json")
    assert not service.preview_stage(stage2["stage_id"], allow_drafts=True)["can_publish"]


@pytest.mark.pr_critical
def test_late_publication_failure_rolls_back_version_and_receipt(tmp_path):
    service = service_at(tmp_path / "rollback.db")
    stage = service.create_stage(source_document(), "json")
    preview = service.preview_stage(stage["stage_id"])
    before = counts(service)
    with pytest.raises(RuntimeError, match="Injected failure"):
        service.publish_stage(
            stage["stage_id"], 1, preview["preview_fingerprint"],
            preview["selected_entity_ids"], "retry-after-rollback",
            fault_at="after_source_version",
        )
    assert counts(service) == before
    result = service.publish_stage(
        stage["stage_id"], 1, preview["preview_fingerprint"],
        preview["selected_entity_ids"], "retry-after-rollback",
    )
    assert result["created"] and counts(service) == (1, 1, 1, 1)


@pytest.mark.pr_critical
@pytest.mark.parametrize("format", ["json", "csv", "xlsx"])
def test_real_codec_export_reimport_is_same_source_no_op(tmp_path, format):
    service = service_at(tmp_path / f"roundtrip-{format}.db")
    authored = source_document()
    authored["entities"].reverse()
    authored["entities"][0]["payload"]["baseline"]["attributes"].reverse()
    original = service.create_stage(authored, "json")
    published = publish(service, original["stage_id"])
    data = service.export_version(published["package_id"], 1, format)
    imported = service.create_stage(data, format)
    preview = service.preview_stage(imported["stage_id"])
    assert preview["can_publish"], preview
    assert preview["publication"] == "unchanged"
    assert preview["source_fingerprint"] == published["source_fingerprint"]
    repeated = publish(service, imported["stage_id"], "roundtrip")
    assert repeated["created"] is False
    assert repeated["document"] == published["document"]
    assert len(service.list_versions(published["package_id"])) == 1


@pytest.mark.pr_critical
def test_corrupt_persistent_source_and_staging_fail_closed(tmp_path):
    service = service_at(tmp_path / "corrupt.db")
    document = source_document()
    stage = service.create_stage(document, "json")
    publish(service, stage["stage_id"])
    with service.repository._session_factory.begin() as session:
        row = session.get(PlayerPackageSourceVersionModel, (document["package_id"], 1))
        row.document_json = row.document_json.replace("Ukázkový", "Changed")
    with pytest.raises(PlayerPackageSourceError, match="fingerprint"):
        service.get_version(document["package_id"])
    with service.repository._session_factory.begin() as session:
        row = session.get(PlayerPackageStageModel, stage["stage_id"])
        row.revision += 1
    with pytest.raises(PlayerPackageSourceError, match="fingerprint"):
        service.get_stage(stage["stage_id"])


@pytest.mark.pr_critical
def test_json_duplicate_keys_remain_repairable_stage_error(tmp_path):
    service = service_at(tmp_path / "syntax.db")
    stage = service.create_stage(b'{"package_id":"a","package_id":"b"}', "json")
    assert stage["document"] is None
    assert stage["issues"][0]["code"] == "invalid_json"
    assert not service.preview_stage(stage["stage_id"])["can_publish"]
    repaired = service.revise_stage(stage["stage_id"], 1, document=source_document())
    assert repaired["revision"] == 2
    assert service.preview_stage(stage["stage_id"])["can_publish"]


@pytest.mark.pr_critical
def test_exported_higher_version_is_an_honest_import_anchor_in_empty_registry(tmp_path):
    source = service_at(tmp_path / "source-origin.db")
    original = source_document()
    first = source.create_stage(original, "json")
    v1 = publish(source, first["stage_id"])
    edited = deepcopy(original)
    edited["source_version"] = 2
    edited["parent_source_fingerprint"] = v1["source_fingerprint"]
    edited["entities"][0]["payload"]["nickname"] = "Second version"
    second = source.create_stage(edited, "json")
    v2 = publish(source, second["stage_id"], "source-second")

    target = service_at(tmp_path / "source-target.db")
    imported = target.create_stage(source.export_version(original["package_id"], 2), "json")
    preview = target.preview_stage(imported["stage_id"])
    assert preview["can_publish"]
    assert preview["source_history_start_version"] == 2
    assert preview["source_history_complete_from_v1"] is False
    copied = publish(target, imported["stage_id"])
    assert copied["document"] == v2["document"]
    assert copied["source_fingerprint"] == v2["source_fingerprint"]
    assert target.list_versions(original["package_id"]) == [{
        "package_id": original["package_id"], "source_version": 2,
        "source_fingerprint": v2["source_fingerprint"],
    }]
    with pytest.raises(PlayerPackageSourceError, match="not found"):
        target.get_version(original["package_id"], 1)
    assert target.list_packages()[0]["source_history_complete_from_v1"] is False


@pytest.mark.pr_critical
@pytest.mark.parametrize("bad_field,bad_value", [
    ("entity_schema_version", True),
    ("entity_schema_version", 1.0),
    ("valid", 1),
    ("reference_schema", True),
    ("reference_schema", "1"),
])
def test_raw_entity_envelope_types_cannot_be_coerced_before_validation(tmp_path, bad_field, bad_value):
    service = service_at(tmp_path / "strict-source.db")
    source = source_document()
    invalid = source["entities"][1]
    if bad_field == "reference_schema":
        invalid["references"][0]["minimum_schema_version"] = bad_value
    else:
        invalid[bad_field] = bad_value
    stage = service.create_stage(source, "json")
    preview = service.preview_stage(stage["stage_id"])
    assert not preview["can_publish"]
    assert preview["rows"][1]["status"] == "invalid"
    assert any(issue["code"] in {"integer_type", "bool_type"} for issue in preview["rows"][1]["issues"])
    selected = [source["entities"][0]["source_entity_id"]]
    result = publish(service, stage["stage_id"], selected=selected)
    assert len(result["document"]["entities"]) == 1


@pytest.mark.pr_critical
def test_physical_csv_row_order_does_not_mislabel_semantic_errors(tmp_path):
    from beta_engine.application.player_package_tabular import export_player_table

    source = source_document()
    source["entities"][1]["payload"]["height_cm"] = -1
    records = list(csv.reader(io.StringIO(export_player_table(source, "csv").decode("utf-8"))))
    assert len(records) == 4
    records[2:] = reversed(records[2:])
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(records)
    service = service_at(tmp_path / "row-order.db")
    stage = service.create_stage(stream.getvalue().encode(), "csv")
    review = service.preview_stage(stage["stage_id"])
    bad = next(row for row in review["rows"] if row["source_entity_id"] == source["entities"][1]["source_entity_id"])
    assert bad["row_number"] == 3
    assert any(issue["field"] == "height_cm" for issue in bad["issues"])
    good = next(row for row in review["rows"] if row["source_entity_id"] == source["entities"][0]["source_entity_id"])
    assert good["row_number"] == 4 and good["status"] == "ready"


@pytest.mark.pr_critical
def test_plain_table_assigns_namespace_and_missing_ids_once_in_persistent_staging(tmp_path):
    from beta_engine.application.player_package_tabular import export_player_table

    records = list(csv.reader(io.StringIO(export_player_table(source_document(), "csv").decode("utf-8"))))
    # An ordinary authored table has neither canonical manifest nor source IDs.
    header, *players = records[1:]
    identity_column = header.index("source_entity_id")
    del header[identity_column]
    for player in players:
        del player[identity_column]
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows([header, *players])
    service = service_at(tmp_path / "identity.db")
    staged = service.create_stage(stream.getvalue().encode(), "csv")
    source_ids = [entity["source_entity_id"] for entity in staged["document"]["entities"]]
    assert len(source_ids) == len(set(source_ids)) == 2
    assert staged["document"]["package_id"].startswith("players-")
    assert len(staged["identity_assignments"]) == 3
    assert service.get_stage(staged["stage_id"]) == staged
    assert service.preview_stage(staged["stage_id"])["can_publish"]
    edited = deepcopy(staged["document"])
    edited["entities"].reverse()
    revised = service.revise_stage(staged["stage_id"], 1, document=edited)
    assert [entity["source_entity_id"] for entity in revised["document"]["entities"]] == list(reversed(source_ids))
    assert revised["document"]["package_id"] == staged["document"]["package_id"]


@pytest.mark.pr_critical
@pytest.mark.parametrize("depth", [80, 1500])
def test_deep_json_upload_becomes_persisted_repairable_issue(tmp_path, depth):
    service = service_at(tmp_path / "source.db")
    raw = ('{"nested":' + "[" * depth + "0" + "]" * depth + "}").encode()
    stage = service.create_stage(raw, "json")
    assert stage["document"] is None
    assert stage["issues"][0]["code"] == "invalid_json"
    assert counts(service) == (1, 1, 0, 0)
    assert service.get_stage(stage["stage_id"]) == stage
    repaired = service.revise_stage(
        stage["stage_id"], 1, document=source_document()
    )
    assert repaired["revision"] == 2
    assert service.preview_stage(stage["stage_id"])["can_publish"] is True


@pytest.mark.pr_critical
def test_deep_candidate_revision_is_rejected_before_any_write(tmp_path):
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(source_document(), "json")
    deep = {}
    cursor = deep
    for _ in range(1500):
        child = {}
        cursor["nested"] = child
        cursor = child
    before = counts(service)
    with pytest.raises(PlayerPackageSourceError) as error:
        service.revise_stage(stage["stage_id"], 1, document=deep)
    assert error.value.code == "json_too_deep"
    assert counts(service) == before
    assert service.get_stage(stage["stage_id"]) == stage


@pytest.mark.pr_critical
def test_field_edit_preserves_untouched_float_tokens_and_provenance(tmp_path):
    service = service_at(tmp_path / "source.db")
    original = source_document()
    original["entities"][0]["payload"]["weight_kg"] = 73.0
    original["provenance"]["synthetic_numeric_token"] = 1.0
    stage = service.create_stage(original, "json")
    assert '"weight_kg":73.0' in stage["document_json"]
    assert '"synthetic_numeric_token":1.0' in stage["document_json"]
    revised = service.revise_stage_fields(
        stage["stage_id"], 1,
        edits=[{
            "path": ["entities", 0, "payload", "given_name"],
            "value": "Synthetic repaired name",
        }],
    )
    expected = deepcopy(original)
    expected["entities"][0]["payload"]["given_name"] = "Synthetic repaired name"
    assert type(revised["document"]["entities"][0]["payload"]["weight_kg"]) is float
    assert type(revised["document"]["provenance"]["synthetic_numeric_token"]) is float
    assert revised["document"] == expected
    published = publish(service, stage["stage_id"])
    canonical = CanonicalPackageDocument.model_validate(expected)
    assert published["source_fingerprint"] == canonical.source_fingerprint
    assert service.get_stage(stage["stage_id"])["document_json"] == revised["document_json"]


@pytest.mark.pr_critical
def test_raw_json_revision_preserves_exact_numeric_value_types(tmp_path):
    service = service_at(tmp_path / "source.db")
    original = source_document()
    original["entities"][0]["payload"]["weight_kg"] = 73.0
    original["provenance"]["synthetic_numeric_token"] = 1.0
    stage = service.create_stage(original, "json")
    edited_text = stage["document_json"].replace('"given_name":"Alex"', '"given_name":"Robin"')
    revised = service.revise_stage_json(
        stage["stage_id"], 1, document_json=edited_text
    )
    assert type(revised["document"]["entities"][0]["payload"]["weight_kg"]) is float
    assert type(revised["document"]["provenance"]["synthetic_numeric_token"]) is float
    expected = deepcopy(original)
    for entity in expected["entities"]:
        entity["payload"]["given_name"] = "Robin"
    assert publish(service, stage["stage_id"])["source_fingerprint"] == (
        CanonicalPackageDocument.model_validate(expected).source_fingerprint
    )


@pytest.mark.pr_critical
@pytest.mark.parametrize("edits", [
    [{"path": ["entities", True, "payload"], "value": {}}],
    [{"path": ["entities", -1, "payload"], "value": {}}],
    [{"path": ["entities", 20, "payload"], "value": {}}],
    [{"path": ["entities", "0", "payload"], "value": {}}],
    [{"path": ["missing", "child"], "value": "no auto-created parent"}],
    [{"path": [], "value": {}}],
    [{"path": ["provenance", "absent"], "remove": True}],
    [{"path": ["package_id"], "remove": 1}],
    [{"path": ["package_id"], "remove": True, "value": "ambiguous"}],
    [{"path": ["package_id"]}],
])
def test_invalid_field_edits_never_write_a_revision(tmp_path, edits):
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(source_document(), "json")
    before = counts(service)
    with pytest.raises(PlayerPackageSourceError):
        service.revise_stage_fields(stage["stage_id"], 1, edits=edits)
    assert counts(service) == before
    assert service.get_stage(stage["stage_id"]) == stage


@pytest.mark.pr_critical
def test_field_edit_add_remove_and_stale_revision_are_explicit(tmp_path):
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(source_document(), "json")
    added = service.revise_stage_fields(
        stage["stage_id"], 1,
        edits=[{"path": ["provenance", "synthetic_note"], "value": "added explicitly"}],
    )
    assert added["document"]["provenance"]["synthetic_note"] == "added explicitly"
    with pytest.raises(PlayerPackageSourceError) as error:
        service.revise_stage_fields(
            stage["stage_id"], 1,
            edits=[{"path": ["provenance", "synthetic_note"], "remove": True}],
        )
    assert error.value.code == "stale_stage"
    removed = service.revise_stage_fields(
        stage["stage_id"], 2,
        edits=[{"path": ["provenance", "synthetic_note"], "remove": True}],
    )
    assert removed["revision"] == 3
    assert "synthetic_note" not in removed["document"]["provenance"]


@pytest.mark.pr_critical
@pytest.mark.parametrize("raw", [b'{"provenance":{"text":"\\ud800"}}', b'{"\\ud800":"value"}'])
def test_unpaired_unicode_surrogate_upload_is_repairable(tmp_path, raw):
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(raw, "json")
    assert stage["document"] is None
    assert stage["issues"][0]["code"] == "invalid_json"
    assert counts(service) == (1, 1, 0, 0)
    assert service.get_stage(stage["stage_id"]) == stage


@pytest.mark.pr_critical
def test_unpaired_surrogate_field_revision_does_not_write(tmp_path):
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(source_document(), "json")
    before = counts(service)
    with pytest.raises(ValueError):
        service.revise_stage_fields(
            stage["stage_id"], 1,
            edits=[{"path": ["entities", 0, "payload", "given_name"], "value": "\ud800"}],
        )
    assert counts(service) == before
    assert service.get_stage(stage["stage_id"]) == stage


@pytest.mark.pr_critical
@pytest.mark.parametrize("bad_id", [{"malformed": 1}, ["malformed"], 17, True])
def test_malformed_identity_cannot_break_independent_partial_publication(tmp_path, bad_id):
    service = service_at(tmp_path / "source.db")
    source = source_document()
    source["entities"][1]["source_entity_id"] = bad_id
    stage = service.create_stage(source, "json")
    before = counts(service)

    all_rows = service.preview_stage(stage["stage_id"])
    assert not all_rows["can_publish"]
    assert all_rows["rows"][1]["status"] == "invalid"
    assert all_rows["rows"][1]["selected"] is True
    assert all_rows["rows"][1]["source_entity_id"] is None
    assert any(issue["field"] == "source_entity_id" for issue in all_rows["rows"][1]["issues"])

    valid_id = source["entities"][0]["source_entity_id"]
    selected = service.preview_stage(stage["stage_id"], [valid_id])
    assert selected["can_publish"]
    assert selected["rows"][1]["selected"] is False
    assert counts(service) == before
    published = publish(service, stage["stage_id"], selected=[valid_id])
    assert [entity["source_entity_id"] for entity in published["document"]["entities"]] == [valid_id]
    assert service.get_stage(stage["stage_id"])["document"] == source


@pytest.mark.pr_critical
@pytest.mark.parametrize("token", ["1e9999", "-1e9999", "NaN", "Infinity"])
def test_nonfinite_json_upload_is_persisted_as_repairable_document_error(tmp_path, token):
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(('{"provenance":{"value":' + token + '}}').encode("utf-8"), "json")
    assert stage["document"] is None
    assert stage["issues"][0]["code"] == "invalid_json"
    assert stage["issues"][0]["scope"] == "document"
    assert counts(service) == (1, 1, 0, 0)
    assert service.get_stage(stage["stage_id"]) == stage
    assert not service.preview_stage(stage["stage_id"])["can_publish"]

    repaired = service.revise_stage(stage["stage_id"], 1, document=source_document())
    assert repaired["revision"] == 2
    assert service.preview_stage(stage["stage_id"])["can_publish"]


@pytest.mark.pr_critical
def test_duplicate_csv_coordinates_follow_entity_order_and_never_guess_after_repair(tmp_path):
    from beta_engine.application.player_package_tabular import export_player_table

    source = source_document()
    shared_id = source["entities"][0]["source_entity_id"]
    source["entities"][1]["source_entity_id"] = shared_id
    source["entities"][1]["payload"]["height_cm"] = -1
    independent = deepcopy(source["entities"][0])
    independent["source_entity_id"] = "independent"
    source["entities"].append(independent)
    records = list(csv.reader(io.StringIO(export_player_table(source, "csv").decode("utf-8"), newline="")))
    records[2:] = reversed(records[2:])
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\r\n").writerows(records)
    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(stream.getvalue().encode("utf-8"), "csv")

    preview = service.preview_stage(stage["stage_id"], ["independent"])
    assert preview["can_publish"]
    assert [row["row_number"] for row in preview["rows"]] == [5, 4, 3]
    assert all(
        any(issue["code"] == "duplicate_source_identity" and issue["row_number"] == row["row_number"]
            for issue in row["issues"])
        for row in preview["rows"][:2]
    )
    assert any(issue["field"] == "height_cm" and issue["row_number"] == 4 for issue in preview["rows"][1]["issues"])
    assert preview["rows"][2]["status"] == "ready"

    repaired = deepcopy(stage["document"])
    repaired["entities"][1]["source_entity_id"] = "repaired"
    repaired["entities"][1]["payload"]["height_cm"] = 180
    service.revise_stage(stage["stage_id"], 1, document=repaired)
    after = service.preview_stage(stage["stage_id"])
    assert after["can_publish"]
    assert [row["row_number"] for row in after["rows"]] == [None, None, 3]
    assert all(row["status"] == "ready" for row in after["rows"])


@pytest.mark.pr_critical
def test_field_edit_batch_rolls_back_earlier_detached_edits_on_late_invalid_path(tmp_path):
    service = service_at(tmp_path / "edit-batch.db")
    stage = service.create_stage(source_document(), "json")
    before = counts(service)
    with pytest.raises(PlayerPackageSourceError) as error:
        service.revise_stage_fields(
            stage["stage_id"], 1,
            edits=[
                {"path": ["entities", 0, "payload", "given_name"], "value": "Changed only in candidate"},
                {"path": ["entities", 1, "payload", "baseline", "attributes", 0], "remove": True},
                {"path": ["entities", 2, "payload", "given_name"], "value": "Invalid late edit"},
            ],
        )
    assert error.value.code == "invalid_edit_path"
    assert counts(service) == before
    assert service.get_stage(stage["stage_id"]) == stage


@pytest.mark.pr_critical
@pytest.mark.parametrize("change", ["wrong_selection", "duplicate_selection", "boolean_revision", "bad_created"])
def test_receipt_replay_fails_closed_on_inconsistent_rehashed_metadata(tmp_path, change):
    from beta_engine.domain.run_packages import canonical_hash

    service = service_at(tmp_path / "receipt.db")
    stage = service.create_stage(source_document(), "json")
    preview = service.preview_stage(stage["stage_id"])
    args = (
        stage["stage_id"], stage["revision"], preview["preview_fingerprint"],
        preview["selected_entity_ids"], "receipt-check",
    )
    result = service.publish_stage(*args)
    assert service.publish_stage(*args) == result
    before = counts(service)
    with service.repository._session_factory.begin() as session:
        receipt = session.get(PlayerPackagePublicationReceiptModel, "receipt-check")
        corrupted = json.loads(receipt.payload_json)
        if change == "wrong_selection":
            corrupted["selected_entity_ids"] = ["not-in-document"]
        elif change == "duplicate_selection":
            corrupted["selected_entity_ids"].append(corrupted["selected_entity_ids"][0])
        elif change == "boolean_revision":
            corrupted["stage_revision"] = True
        else:
            corrupted["created"] = 1
        # A self-consistent envelope hash is not sufficient if the metadata
        # contradicts the request/document or has the wrong wire type.
        receipt.payload_json = json.dumps(corrupted, ensure_ascii=False)
        receipt.result_fingerprint = canonical_hash(corrupted)

    with pytest.raises(PlayerPackageSourceError) as error:
        service.publish_stage(*args)
    assert error.value.code == "receipt_corrupt"
    assert counts(service) == before
    assert service.get_version(result["package_id"], result["source_version"])["document"] == result["document"]


@pytest.mark.pr_critical
@pytest.mark.parametrize("kind", ["extra_cells", "formula_not_allowed"])
def test_unrelated_field_edits_preserve_unresolved_sheet_errors(tmp_path, kind):
    from xml.etree import ElementTree as ET

    from beta_engine.application.player_package_tabular import (
        PLAYER_TABLE_COLUMNS, export_player_table,
    )
    from tests.application.test_player_package_tabular import (
        MAIN, csv_bytes, csv_rows, label, mutate_sheet,
    )

    source = source_document()
    good_id, bad_id = [row["source_entity_id"] for row in source["entities"]]
    if kind == "extra_cells":
        records = csv_rows(export_player_table(source, "csv"))
        records[3].append("not represented in JSON")
        records[2:] = reversed(records[2:])
        data, fmt, physical = csv_bytes(records), "csv", 3
    else:
        def formula(sheet):
            address = label(PLAYER_TABLE_COLUMNS.index("payload.given_name") + 1) + "4"
            cell = sheet.find(f".//{{{MAIN}}}c[@r='{address}']")
            cell.clear()
            cell.set("r", address)
            ET.SubElement(cell, f"{{{MAIN}}}f").text = "1+1"

        data = mutate_sheet(export_player_table(source, "xlsx"), formula)
        fmt, physical = "xlsx", 4

    service = service_at(tmp_path / "source.db")
    stage = service.create_stage(data, fmt)
    sid = stage["stage_id"]
    assert not service.preview_stage(sid)["can_publish"]
    for revision, index in enumerate((0, 1), start=1):
        edits = [{"path": ["entities", index, "payload", "height_cm"], "value": 181}]
        if index == 1 and kind == "formula_not_allowed":
            # Re-submitting the same formula text is not a correction.
            edits.append({"path": ["entities", 1, "payload", "given_name"], "value": "=1+1"})
        stage = service.revise_stage_fields(sid, revision, edits=edits)
        preview = service.preview_stage(sid, [bad_id], allow_drafts=True)
        assert not preview["can_publish"]
        bad = preview["rows"][1]
        assert bad["row_number"] == physical
        assert any(issue["code"] == kind for issue in bad["issues"])
        assert service.preview_stage(sid, [good_id])["can_publish"]
        with pytest.raises(PlayerPackageSourceError) as error:
            publish(service, sid, selected=[bad_id], allow_drafts=True)
        assert error.value.code == "publication_blocked"
        assert counts(service)[2:] == (0, 0)

    if kind == "extra_cells":
        with pytest.raises(PlayerPackageSourceError, match="full JSON"):
            service.revise_stage_fields(sid, 3, edits=[
                {"path": ["entities", 1, "payload", "height_cm"], "value": 183},
                {"path": ["entities", 1], "remove": True},
            ])
        assert service.get_stage(sid) == stage
        service.revise_stage_json(sid, 3, document_json=stage["document_json"])
    else:
        service.revise_stage_fields(sid, 3, edits=[
            {"path": ["entities", 1, "payload", "given_name"], "value": "Repaired"},
        ])
    assert publish(service, sid)["created"]
