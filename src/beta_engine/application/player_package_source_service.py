"""Persistent Player source authoring with review-bound explicit publication.

This service never changes a Run. Source publication and later Run application
are separate operations. All source versions and command results are immutable.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import select, text

from beta_engine.application.player_package_source_input import (
    MAX_INPUT_BYTES, STAGE_SCHEMA, PlayerPackageSourceError,
    _check_json_depth, _json, _parse_json, apply_field_edits,
    pending_table_issues, prepare_stage, validate_edit_batch,
)
from beta_engine.application.player_package_source_review import (
    _issue, _pydantic_issues, review_stage_rows, source_identity,
)
from beta_engine.domain.player_packages import inspect_player_entity
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    canonical_hash,
)
from beta_engine.infrastructure.db.player_package_sources import (
    PlayerPackagePublicationReceiptModel,
    PlayerPackageSourceVersionModel,
    PlayerPackageStageModel,
    PlayerPackageStageRevisionModel,
)

@dataclass(frozen=True, slots=True)
class _PublicationCommand:
    stage_id: str
    expected_revision: int
    expected_preview_fingerprint: str
    selected_entity_ids: Any
    command_id: str
    allow_drafts: bool

    def request_fingerprint(self) -> str:
        # Keep the original receipt request wire shape, including None vs [].
        return canonical_hash({
            "stage_id": self.stage_id,
            "expected_revision": self.expected_revision,
            "expected_preview_fingerprint": self.expected_preview_fingerprint,
            "selected_entity_ids": self.selected_entity_ids,
            "allow_drafts": self.allow_drafts,
        })


def _validate_publication_command(command: _PublicationCommand) -> None:
    if not isinstance(command.command_id, str) or not command.command_id.strip():
        raise PlayerPackageSourceError("invalid_command_id", "A command ID is required")
    if len(command.command_id) > 128:
        raise PlayerPackageSourceError("invalid_command_id", "A command ID is required")
    if type(command.expected_revision) is not int or command.expected_revision < 1:
        raise PlayerPackageSourceError("invalid_revision", "A positive revision is required")


def _receipt_identity(result: dict) -> tuple:
    return result["command_id"], result["stage_id"], result["stage_revision"]


def _source_identity_tuple(document: CanonicalPackageDocument) -> tuple:
    return document.package_id, document.source_version, document.source_fingerprint


def _recorded_source_identity(result: dict) -> tuple:
    return result["package_id"], result["source_version"], result["source_fingerprint"]


def _validate_receipt_result(result: dict, receipt, command: _PublicationCommand) -> None:
    recorded_document = CanonicalPackageDocument.model_validate(result["document"])
    expected = (command.command_id, command.stage_id, command.expected_revision)
    if canonical_hash(result) != receipt.result_fingerprint:
        raise ValueError("publication receipt fingerprint or identity mismatch")
    if _receipt_identity(result) != expected or type(result["stage_revision"]) is not int:
        raise ValueError("publication receipt fingerprint or identity mismatch")
    if _recorded_source_identity(result) != _source_identity_tuple(recorded_document):
        raise ValueError("publication receipt fingerprint or identity mismatch")
    if type(result["source_version"]) is not int or type(result["created"]) is not bool:
        raise ValueError("publication receipt has invalid field types")
    selected = result["selected_entity_ids"]
    if not isinstance(selected, list) or any(not isinstance(value, str) for value in selected):
        raise ValueError("publication receipt has invalid selection")
    if len(selected) != len(set(selected)):
        raise ValueError("publication receipt has invalid selection")
    if set(selected) != {entity.source_entity_id for entity in recorded_document.entities}:
        raise ValueError("publication receipt selection differs from its document")
    if command.selected_entity_ids is not None and selected != list(command.selected_entity_ids):
        raise ValueError("publication receipt selection differs from its request")


def _read_receipt(receipt, command: _PublicationCommand, request_fingerprint: str) -> dict:
    if receipt.request_fingerprint != request_fingerprint:
        raise PlayerPackageSourceError(
            "command_reuse", "Command ID was reused with a different request"
        )
    try:
        result = json.loads(receipt.payload_json)
        _validate_receipt_result(result, receipt, command)
        return result
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise PlayerPackageSourceError("receipt_corrupt", str(exc)) from exc


class PlayerPackageSourceService:
    def __init__(self, repository, id_factory: Callable[[], str] | None = None):
        self.repository = repository
        self.id_factory = id_factory or (lambda: str(uuid4()))

    @staticmethod
    def _read_stage(row) -> dict:
        if row is None:
            raise PlayerPackageSourceError("stage_not_found", "Player staging was not found")
        try:
            state = json.loads(row.payload_json)
            if (
                state["schema_version"] != STAGE_SCHEMA
                or state["stage_id"] != row.stage_id
                or state["revision"] != row.revision
                or type(state["revision"]) is not int
                or state["revision"] < 1
                or canonical_hash(state) != row.fingerprint
            ):
                raise ValueError("stage fingerprint or identity mismatch")
        except (KeyError, TypeError, ValueError) as exc:
            raise PlayerPackageSourceError("stage_corrupt", str(exc)) from exc
        return state

    def _stage_in_session(self, session, stage_id: str) -> dict:
        row = session.get(PlayerPackageStageModel, stage_id)
        state = self._read_stage(row)
        historical = session.get(
            PlayerPackageStageRevisionModel, (stage_id, state["revision"])
        )
        if (
            historical is None or historical.fingerprint != row.fingerprint
            or historical.payload_json != row.payload_json
        ):
            raise PlayerPackageSourceError(
                "stage_corrupt", "Current staging differs from its immutable revision"
            )
        return state

    @staticmethod
    def _stage_response(state: dict) -> dict:
        return {
            **deepcopy(state), "stage_fingerprint": canonical_hash(state),
            "document_json": (
                _json(state["document"]) if state.get("document") is not None else None
            ),
        }

    @staticmethod
    def _store_stage(session, state: dict, row=None) -> None:
        payload = _json(state)
        fingerprint = canonical_hash(state)
        if row is None:
            row = PlayerPackageStageModel(stage_id=state["stage_id"])
            session.add(row)
        row.revision = state["revision"]
        row.fingerprint = fingerprint
        row.payload_json = payload
        session.add(PlayerPackageStageRevisionModel(
            stage_id=state["stage_id"], revision=state["revision"],
            fingerprint=fingerprint, payload_json=payload,
        ))

    def create_stage(self, data: bytes | str | dict, format: str) -> dict:
        state = prepare_stage(data, format, self.id_factory)
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            if session.get(PlayerPackageStageModel, state["stage_id"]) is not None:
                raise PlayerPackageSourceError("stage_id_collision", "Staging ID already exists")
            self._store_stage(session, state)
        return self._stage_response(state)

    def get_stage(self, stage_id: str) -> dict:
        with self.repository._session_factory() as session:
            return self._stage_response(self._stage_in_session(session, stage_id))

    def revise_stage(
        self, stage_id: str, expected_revision: int, *, document: dict
    ) -> dict:
        """Explicitly replace the editable candidate, retaining immutable originals.

        JSON authoring supersedes parser diagnostics from the original upload.
        The original cells/issues remain in earlier staging revisions. Semantic
        errors are recomputed by preview and cannot be waived by this operation.
        """
        return self._save_revision(stage_id, expected_revision, document, issues=None)

    def _save_revision(self, stage_id, expected_revision, document, *, issues):
        if not isinstance(document, dict):
            raise PlayerPackageSourceError("invalid_document", "Candidate must be an object")
        _check_json_depth(document)
        _json(document)  # Reject non-JSON and non-finite data before taking a writer.
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            previous = self._stage_in_session(session, stage_id)
            if type(expected_revision) is not int or previous["revision"] != expected_revision:
                raise PlayerPackageSourceError("stale_stage", "Staging changed; reload it")
            state = {
                **previous, "revision": expected_revision + 1,
                "previous_fingerprint": canonical_hash(previous),
                "document": deepcopy(document), "issues": issues or [],
                "correction_kind": "explicit_document_revision" if issues is None else "field_revision",
            }
            self._store_stage(
                session, state, session.get(PlayerPackageStageModel, stage_id)
            )
        return self._stage_response(state)

    def revise_stage_fields(
        self, stage_id: str, expected_revision: int, *, edits: list[dict]
    ) -> dict:
        """Patch server-owned JSON values without browser number round-tripping.

        Only the explicitly addressed fields change. A second revision check in
        _save_revision closes the race between the read and the transactional write.
        """
        validate_edit_batch(edits)
        stage = self.get_stage(stage_id)
        if type(expected_revision) is not int or stage["revision"] != expected_revision:
            raise PlayerPackageSourceError("stale_stage", "Staging changed; reload it")
        document = stage["document"]
        if not isinstance(document, dict):
            raise PlayerPackageSourceError(
                "invalid_document", "Repair the JSON document before editing fields"
            )
        # get_stage already returns a detached copy; no persistence is touched yet.
        apply_field_edits(document, edits)
        return self._save_revision(
            stage_id, expected_revision, document, issues=pending_table_issues(stage, edits),
        )

    def revise_stage_json(
        self, stage_id: str, expected_revision: int, *, document_json: str
    ) -> dict:
        """Parse the original editor text on the server, retaining JSON numbers."""
        if not isinstance(document_json, str):
            raise PlayerPackageSourceError("invalid_json", "JSON text is required")
        data = document_json.encode("utf-8")
        if len(data) > MAX_INPUT_BYTES:
            raise PlayerPackageSourceError("input_too_large", "Player input exceeds 20 MiB")
        parsed = _parse_json(data)
        if parsed["issues"] or parsed["document"] is None:
            message = parsed["issues"][0]["message"] if parsed["issues"] else "Invalid JSON"
            raise PlayerPackageSourceError("invalid_json", message)
        return self.revise_stage(
            stage_id, expected_revision, document=parsed["document"]
        )

    @staticmethod
    def _read_version(row) -> dict:
        try:
            document = CanonicalPackageDocument.model_validate_json(row.document_json)
            if (
                document.package_type.value != "Player"
                or document.package_id != row.package_id
                or document.source_version != row.source_version
                or document.source_fingerprint != row.fingerprint
            ):
                raise ValueError("source version identity or fingerprint mismatch")
            if document.explicit_scope != ("players",) or document.children:
                raise ValueError("invalid Player source scope")
            for entity in document.entities:
                inspection = inspect_player_entity(entity)
                if inspection.issues or not entity.valid:
                    raise ValueError("invalid stored Player definition")
        except (TypeError, ValueError) as exc:
            raise PlayerPackageSourceError("source_corrupt", str(exc)) from exc
        return {
            "package_id": row.package_id, "source_version": row.source_version,
            "source_fingerprint": row.fingerprint,
            "document": document.model_dump(mode="json"),
        }

    def _versions_in_session(self, session, package_id: str) -> list[dict]:
        versions = [
            self._read_version(row)
            for row in session.scalars(
                select(PlayerPackageSourceVersionModel)
                .where(PlayerPackageSourceVersionModel.package_id == package_id)
                .order_by(PlayerPackageSourceVersionModel.source_version)
            )
        ]
        previous = None
        for version in versions:
            parent = version["document"]["parent_source_fingerprint"]
            if previous is None:
                # The first observed immutable version may be a portable export
                # from another registry. Its unobserved predecessors are not
                # fabricated or claimed to have been verified.
                valid = (
                    (version["source_version"] == 1 and parent is None)
                    or (version["source_version"] > 1 and parent is not None)
                )
            else:
                valid = (
                    version["source_version"] == previous["source_version"] + 1
                    and parent == previous["source_fingerprint"]
                )
            if not valid:
                raise PlayerPackageSourceError(
                    "source_corrupt", "Observed source version ancestry is inconsistent"
                )
            previous = version
        return versions

    def _preview_in_session(
        self, session, state: dict, selected_entity_ids, allow_drafts: bool
    ) -> dict:
        if type(allow_drafts) is not bool:
            raise PlayerPackageSourceError("invalid_selection", "allow_drafts must be boolean")
        raw = state.get("document")
        global_issues = []
        entities = []
        envelope = None
        if not isinstance(raw, dict):
            global_issues.append(_issue("invalid_document", None, "No editable document"))
        else:
            raw_entities = raw.get("entities")
            if not isinstance(raw_entities, list):
                global_issues.append(_issue(
                    "invalid_entities", "entities", "Player entities must be an array"
                ))
            else:
                entities = raw_entities
            try:
                envelope = CanonicalPackageDocument.model_validate({**raw, "entities": []})
                if (
                    envelope.package_type.value != "Player"
                    or envelope.explicit_scope != ("players",)
                    or envelope.children
                    or type(raw.get("source_version")) is not int
                    or type(raw.get("schema_version", 1)) is not int
                ):
                    raise ValueError("Expected a Player leaf with players scope and integer versions")
            except ValidationError as exc:
                global_issues.extend(_pydantic_issues(exc))
            except ValueError as exc:
                global_issues.append(_issue("invalid_manifest", None, str(exc)))

        ids = [source_identity(entity) for entity in entities]
        known_ids = {source_id for source_id in ids if source_id is not None}
        if selected_entity_ids is None:
            selected = list(dict.fromkeys(value for value in ids if isinstance(value, str)))
            select_all = True
        else:
            if (
                not isinstance(selected_entity_ids, (list, tuple))
                or any(not isinstance(value, str) for value in selected_entity_ids)
                or len(set(selected_entity_ids)) != len(selected_entity_ids)
            ):
                raise PlayerPackageSourceError(
                    "invalid_selection", "Selected entity IDs must be unique strings"
                )
            selected = list(selected_entity_ids)
            select_all = False
        unknown = set(selected) - known_ids
        if unknown:
            global_issues.append(_issue(
                "unknown_selection", "selected_entity_ids",
                "Selection contains an unknown source entity",
            ))
        rows = review_stage_rows(state, entities, selected, select_all, allow_drafts)
        global_issues.extend(rows.global_issues)
        row_reviews = rows.rows
        selected_models = rows.selected_models
        selected_blocked = rows.selected_blocked
        source = None
        source_fingerprint = None
        if envelope is not None and not global_issues and not selected_blocked:
            try:
                source_model = CanonicalPackageDocument.model_validate({
                    **envelope.model_dump(mode="json"),
                    "entities": [entity.model_dump(mode="json") for entity in selected_models],
                })
                source = source_model.model_dump(mode="json")
                source_fingerprint = source_model.source_fingerprint
            except ValidationError as exc:
                global_issues.extend(_pydantic_issues(exc))
        versions = self._versions_in_session(session, envelope.package_id) if envelope else []
        latest = versions[-1] if versions else None
        publication = "blocked"
        if source is not None:
            known = next(
                (version for version in versions
                 if version["source_version"] == source["source_version"]),
                None,
            )
            if known:
                if known["source_fingerprint"] == source_fingerprint:
                    publication = "unchanged"
                else:
                    global_issues.append(_issue(
                        "source_version_divergence", "source_version",
                        "This immutable version already has different content; propose a new version",
                    ))
            elif latest is None:
                valid_anchor = (
                    (source["source_version"] == 1 and source["parent_source_fingerprint"] is None)
                    or (source["source_version"] > 1 and source["parent_source_fingerprint"] is not None)
                )
                if not valid_anchor:
                    global_issues.append(_issue(
                        "invalid_initial_version", "source_version",
                        "Version 1 has no parent; a higher imported version must preserve its parent fingerprint",
                    ))
                else:
                    publication = "create"
            elif (
                source["source_version"] != latest["source_version"] + 1
                or source["parent_source_fingerprint"] != latest["source_fingerprint"]
            ):
                global_issues.append(_issue(
                    "source_ancestry_conflict", "parent_source_fingerprint",
                    "A new source version must extend the current latest version exactly",
                ))
            else:
                publication = "new_version"
        can_publish = source is not None and not global_issues and not selected_blocked
        if not can_publish:
            publication = "blocked"
        result = {
            "stage_id": state["stage_id"], "revision": state["revision"],
            "stage_fingerprint": canonical_hash(state),
            "selected_entity_ids": selected, "allow_drafts": allow_drafts,
            "rows": row_reviews, "issues": global_issues,
            "source_document": source, "source_fingerprint": source_fingerprint,
            "latest_source_version": latest["source_version"] if latest else None,
            "latest_source_fingerprint": latest["source_fingerprint"] if latest else None,
            "publication": publication, "can_publish": can_publish,
            "source_scope_only": True,
            "source_history_start_version": (
                versions[0]["source_version"] if versions else
                (source["source_version"] if source is not None else None)
            ),
            "source_history_complete_from_v1": (
                versions[0]["source_version"] == 1 if versions else
                (source["source_version"] == 1 if source is not None else False)
            ),
        }
        return {**result, "preview_fingerprint": canonical_hash(result)}

    def preview_stage(
        self, stage_id: str, selected_entity_ids=None, allow_drafts: bool = False
    ) -> dict:
        with self.repository._session_factory() as session:
            return self._preview_in_session(
                session, self._stage_in_session(session, stage_id),
                selected_entity_ids, allow_drafts,
            )

    def publish_stage(
        self, stage_id: str, expected_revision: int,
        expected_preview_fingerprint: str, selected_entity_ids,
        command_id: str, allow_drafts: bool = False, *, fault_at: str | None = None,
    ) -> dict:
        command = _PublicationCommand(
            stage_id, expected_revision, expected_preview_fingerprint,
            selected_entity_ids, command_id, allow_drafts,
        )
        _validate_publication_command(command)
        request_fingerprint = command.request_fingerprint()
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            receipt = session.get(PlayerPackagePublicationReceiptModel, command.command_id)
            if receipt is not None:
                return _read_receipt(receipt, command, request_fingerprint)
            preview = self._review_publication(session, command)
            result = self._store_publication(session, command, preview, request_fingerprint, fault_at)
        return deepcopy(result)

    def _review_publication(self, session, command: _PublicationCommand) -> dict:
        state = self._stage_in_session(session, command.stage_id)
        if state["revision"] != command.expected_revision:
            raise PlayerPackageSourceError("stale_stage", "Staging changed; preview again")
        preview = self._preview_in_session(
            session, state, command.selected_entity_ids, command.allow_drafts
        )
        if preview["preview_fingerprint"] != command.expected_preview_fingerprint:
            raise PlayerPackageSourceError(
                "stale_preview", "Selection, source history or staging changed; preview again"
            )
        if not preview["can_publish"]:
            raise PlayerPackageSourceError(
                "publication_blocked", "Selected definitions require correction or explicit Draft consent"
            )
        return preview

    @staticmethod
    def _store_publication(session, command: _PublicationCommand, preview: dict,
                           request_fingerprint: str, fault_at: str | None) -> dict:
        document = preview["source_document"]
        created = preview["publication"] != "unchanged"
        if created:
            session.add(PlayerPackageSourceVersionModel(
                package_id=document["package_id"],
                source_version=document["source_version"],
                fingerprint=preview["source_fingerprint"],
                document_json=_json(document),
            ))
            session.flush()
        if fault_at == "after_source_version":
            raise RuntimeError("Injected failure after source version creation")
        result = {
            "command_id": command.command_id, "stage_id": command.stage_id,
            "stage_revision": command.expected_revision,
            "package_id": document["package_id"],
            "source_version": document["source_version"],
            "source_fingerprint": preview["source_fingerprint"],
            "selected_entity_ids": preview["selected_entity_ids"],
            "created": created, "document": document,
        }
        session.add(PlayerPackagePublicationReceiptModel(
            command_id=command.command_id, request_fingerprint=request_fingerprint,
            result_fingerprint=canonical_hash(result), payload_json=_json(result),
        ))
        return result

    def get_version(self, package_id: str, source_version: int | None = None) -> dict:
        with self.repository._session_factory() as session:
            versions = self._versions_in_session(session, package_id)
            if source_version is None and versions:
                return versions[-1]
            for version in versions:
                if version["source_version"] == source_version:
                    return version
        raise PlayerPackageSourceError("source_not_found", "Player source version was not found")

    def list_versions(self, package_id: str) -> list[dict]:
        with self.repository._session_factory() as session:
            return [
                {key: value for key, value in version.items() if key != "document"}
                for version in self._versions_in_session(session, package_id)
            ]

    def list_packages(self) -> list[dict]:
        with self.repository._session_factory() as session:
            package_ids = list(session.scalars(
                select(PlayerPackageSourceVersionModel.package_id).distinct().order_by(
                    PlayerPackageSourceVersionModel.package_id
                )
            ))
            result = []
            for package_id in package_ids:
                versions = self._versions_in_session(session, package_id)
                latest = versions[-1]
                result.append({
                    "package_id": package_id,
                    "source_version": latest["source_version"],
                    "source_fingerprint": latest["source_fingerprint"],
                    "version_count": len(versions),
                    "entity_count": len(latest["document"]["entities"]),
                    "source_history_start_version": versions[0]["source_version"],
                    "source_history_complete_from_v1": versions[0]["source_version"] == 1,
                    "provenance": latest["document"]["provenance"],
                })
            return result

    def export_version(
        self, package_id: str, source_version: int | None = None, format: str = "json"
    ) -> bytes:
        document = self.get_version(package_id, source_version)["document"]
        if format == "json":
            return (_json(document) + "\n").encode("utf-8")
        if format not in {"csv", "xlsx"}:
            raise PlayerPackageSourceError("unsupported_format", "Use JSON, CSV or XLSX")
        from beta_engine.application.player_package_tabular import export_player_table
        return export_player_table(document, format)
