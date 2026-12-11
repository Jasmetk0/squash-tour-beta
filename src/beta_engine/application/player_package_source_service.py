"""Persistent Player source authoring with review-bound explicit publication.

This service never changes a Run. Source publication and later Run application
are separate operations. All source versions and command results are immutable.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from copy import deepcopy
from typing import Any, Callable
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import select, text

from beta_engine.domain.player_packages import inspect_player_entity
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    canonical_hash,
)
from beta_engine.infrastructure.db.player_package_sources import (
    PlayerPackagePublicationReceiptModel,
    PlayerPackageSourceVersionModel,
    PlayerPackageStageModel,
    PlayerPackageStageRevisionModel,
)

STAGE_SCHEMA = "player_package_stage.v1"
MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_JSON_DEPTH = 64


class PlayerPackageSourceError(ValueError):
    """Stable API-facing error code; transport decides localization/status."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _check_json_depth(value: Any) -> None:
    """Bound untrusted nesting iteratively before recursive validation/copying."""
    pending = [(value, 0)]
    while pending:
        current, depth = pending.pop()
        if depth > MAX_JSON_DEPTH:
            raise PlayerPackageSourceError(
                "json_too_deep", f"JSON nesting exceeds {MAX_JSON_DEPTH} levels"
            )
        if isinstance(current, str):
            # JSON permits escaped lone surrogates, while canonical UTF-8 bytes
            # and SQLite text do not. Keep valid Unicode unchanged.
            try:
                current.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise PlayerPackageSourceError(
                    "invalid_unicode", "JSON text contains an unpaired Unicode surrogate"
                ) from exc
        elif isinstance(current, dict):
            for key, child in current.items():
                pending.extend(((key, depth + 1), (child, depth + 1)))
        elif isinstance(current, (list, tuple)):
            pending.extend((child, depth + 1) for child in current)


def _json(value: Any) -> str:
    try:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False
        )
    except RecursionError as exc:
        raise PlayerPackageSourceError(
            "json_too_deep", "JSON nesting exceeds the supported depth"
        ) from exc
    except (TypeError, ValueError) as exc:
        raise PlayerPackageSourceError("invalid_json", str(exc)) from exc


def _issue(code: str, field: str | None, message: str, **location) -> dict:
    return {
        "code": code, "field": field, "message": message,
        "row_number": location.get("row_number"), "sheet": location.get("sheet"),
        "scope": location.get("scope", "row" if location.get("row_number") is not None else "document"),
    }


def _duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _parse_json(data: bytes) -> dict:
    try:
        value = json.loads(
            data.decode("utf-8-sig"), object_pairs_hook=_duplicate_keys,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ValueError(f"Non-finite JSON value: {value}")
            ),
        )
        if not isinstance(value, dict):
            raise ValueError("A Player Package must be a JSON object")
        _check_json_depth(value)
        return {"document": value, "rows": [], "issues": [], "metadata_present": True}
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        return {
            "document": None, "rows": [],
            "issues": [_issue("invalid_json", None, str(exc))],
            "metadata_present": True,
        }


def _raw_entity_issues(value: Any, **location) -> list[dict]:
    """Reject raw envelope coercions before generic Pydantic parsing."""
    if not isinstance(value, dict):
        return []
    issues = []
    if type(value.get("entity_schema_version", 1)) is not int:
        issues.append(_issue(
            "integer_type", "entity_schema_version",
            "Entity schema version must be an integer, not boolean or text", **location
        ))
    if type(value.get("valid", True)) is not bool:
        issues.append(_issue(
            "bool_type", "valid", "The valid flag must be a boolean", **location
        ))
    references = value.get("references", [])
    if isinstance(references, (list, tuple)):
        for index, reference in enumerate(references):
            if (
                isinstance(reference, dict)
                and type(reference.get("minimum_schema_version", 1)) is not int
            ):
                issues.append(_issue(
                    "integer_type", f"references.{index}.minimum_schema_version",
                    "Reference schema version must be an integer, not boolean or text",
                    **location,
                ))
    return issues


def _pydantic_issues(exc: ValidationError, prefix: str = "", **location) -> list[dict]:
    return [
        _issue(
            "invalid_" + error["type"],
            ".".join(filter(None, (prefix, ".".join(str(p) for p in error["loc"])))),
            error["msg"], **location,
        )
        for error in exc.errors(include_url=False)
    ]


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
        if format not in {"json", "csv", "xlsx"}:
            raise PlayerPackageSourceError("unsupported_format", "Use JSON, CSV or XLSX")
        if isinstance(data, dict):
            if format != "json":
                raise PlayerPackageSourceError("invalid_input", "Object input requires JSON")
            _check_json_depth(data)
            data = _json(data).encode("utf-8")
        elif isinstance(data, str):
            data = data.encode("utf-8")
        if not isinstance(data, bytes):
            raise PlayerPackageSourceError("invalid_input", "Input must be file bytes")
        if len(data) > MAX_INPUT_BYTES:
            raise PlayerPackageSourceError("input_too_large", "Player input exceeds 20 MiB")
        if format == "json":
            parsed = _parse_json(data)
        else:
            from beta_engine.application.player_package_tabular import parse_player_table
            try:
                parsed = parse_player_table(data, format)
                _check_json_depth(parsed)
            except (PlayerPackageSourceError, RecursionError) as exc:
                parsed = {
                    "document": None, "rows": [],
                    "issues": [_issue(getattr(exc, "code", "json_too_deep"), None, str(exc))],
                    "metadata_present": True,
                }

        document = deepcopy(parsed.get("document"))
        parser_issues = deepcopy(parsed.get("issues", []))
        assignments = []
        # A plain user table is a new authored source. Generate identity once,
        # record it in staging, and show it before any source publication.
        if not parsed.get("metadata_present", True) and isinstance(document, dict):
            package_id = "players-" + self.id_factory()
            document = {
                "schema_version": 1, "package_type": "Player",
                "package_id": package_id, "source_version": 1,
                "parent_source_fingerprint": None,
                "provenance": {"origin": "table_authoring"},
                "explicit_scope": ["players"], "children": [],
                "entities": document.get("entities", []),
            }
            assignments.append({"field": "package_id", "value": package_id})
            for index, entity in enumerate(document["entities"]):
                if isinstance(entity, dict) and not entity.get("source_entity_id"):
                    source_id = "player-" + self.id_factory()
                    entity["source_entity_id"] = source_id
                    assignments.append({
                        "field": f"entities.{index}.source_entity_id", "value": source_id
                    })
            parser_issues = [
                issue for issue in parser_issues if issue.get("code") != "missing_metadata"
            ]
        rows = deepcopy(parsed.get("rows", []))
        entity_index = 0
        for index, row in enumerate(rows):
            row["staging_row_id"] = f"row-{index + 1}"
            if isinstance(row.get("entity"), dict):
                candidate_index = row.get("entity_index", entity_index)
                if (
                    isinstance(document, dict)
                    and type(candidate_index) is int
                    and 0 <= candidate_index < len(document.get("entities", []))
                    and isinstance(document["entities"][candidate_index], dict)
                ):
                    row["entity"]["source_entity_id"] = document["entities"][candidate_index].get(
                        "source_entity_id"
                    )
                entity_index += 1
        state = {
            "schema_version": STAGE_SCHEMA,
            "stage_id": self.id_factory(), "revision": 1,
            "previous_fingerprint": None, "format": format,
            "source_sha256": hashlib.sha256(data).hexdigest(),
            "document": document, "rows": rows, "issues": parser_issues,
            "identity_assignments": assignments,
        }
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
                "document": deepcopy(document), "issues": [],
                "correction_kind": "explicit_document_revision",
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
        revise_stage closes the race between the read and the transactional write.
        """
        if not isinstance(edits, list) or len(edits) > 10000:
            raise PlayerPackageSourceError(
                "invalid_edits", "Use an array of at most 10000 field edits"
            )
        _check_json_depth(edits)
        _json(edits)
        stage = self.get_stage(stage_id)
        if type(expected_revision) is not int or stage["revision"] != expected_revision:
            raise PlayerPackageSourceError("stale_stage", "Staging changed; reload it")
        document = stage["document"]
        if not isinstance(document, dict):
            raise PlayerPackageSourceError(
                "invalid_document", "Repair the JSON document before editing fields"
            )
        # get_stage already returns a detached copy; no persistence is touched yet.
        for edit in edits:
            if (
                not isinstance(edit, dict)
                or set(edit) - {"path", "value", "remove"}
                or not isinstance(edit.get("path"), list)
                or not 1 <= len(edit["path"]) <= MAX_JSON_DEPTH
                or any(type(key) not in (str, int) for key in edit["path"])
                or type(edit.get("remove", False)) is not bool
            ):
                raise PlayerPackageSourceError("invalid_edits", "Invalid field edit")
            remove = edit.get("remove", False)
            if (remove and "value" in edit) or (not remove and "value" not in edit):
                raise PlayerPackageSourceError(
                    "invalid_edits", "Supply either a replacement value or remove=true"
                )
            parent = document
            for key in edit["path"][:-1]:
                if isinstance(parent, dict) and type(key) is str and key in parent:
                    parent = parent[key]
                elif (
                    isinstance(parent, list) and type(key) is int
                    and 0 <= key < len(parent)
                ):
                    parent = parent[key]
                else:
                    raise PlayerPackageSourceError(
                        "invalid_edit_path", "An intermediate field does not exist"
                    )
            key = edit["path"][-1]
            if isinstance(parent, dict) and type(key) is str:
                if remove:
                    if key not in parent:
                        raise PlayerPackageSourceError(
                            "invalid_edit_path", "The removed field does not exist"
                        )
                    del parent[key]
                else:
                    parent[key] = deepcopy(edit["value"])
            elif (
                isinstance(parent, list) and type(key) is int
                and 0 <= key < len(parent)
            ):
                if remove:
                    del parent[key]
                else:
                    parent[key] = deepcopy(edit["value"])
            else:
                raise PlayerPackageSourceError(
                    "invalid_edit_path", "The target field or array index is invalid"
                )
        return self.revise_stage(stage_id, expected_revision, document=document)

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

    @staticmethod
    def _location(state: dict, index: int) -> dict:
        rows = state.get("rows", [])
        candidate = state.get("document") or {}
        entities = candidate.get("entities", [])
        entity = entities[index] if index < len(entities) else None
        source_id = entity.get("source_entity_id") if isinstance(entity, dict) else None
        matches = [
            row for row in rows
            if source_id is not None
            and isinstance(row.get("entity"), dict)
            and row["entity"].get("source_entity_id") == source_id
        ]
        if len(matches) == 1:
            row = matches[0]
        elif state["revision"] == 1:
            # Export order metadata may restore a different candidate order
            # from physical spreadsheet rows. Never confuse those coordinates.
            indexed = [row for row in rows if row.get("entity_index") == index]
            if len(indexed) == 1:
                row = indexed[0]
            else:
                entity_rows = [row for row in rows if isinstance(row.get("entity"), dict)]
                row = entity_rows[index] if index < len(entity_rows) else {}
        else:
            # After an explicit JSON replacement, an unmatched/ambiguous name
            # has no truthful original cell location.
            row = {}
        return {"row_number": row.get("row_number"), "sheet": row.get("sheet")}

    def _preview_in_session(
        self, session, state: dict, selected_entity_ids, allow_drafts: bool
    ) -> dict:
        if type(allow_drafts) is not bool:
            raise PlayerPackageSourceError("invalid_selection", "allow_drafts must be boolean")
        raw = state.get("document")
        global_issues = []
        row_reviews = []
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

        ids = [
            entity.get("source_entity_id") if isinstance(entity, dict) else None
            for entity in entities
        ]
        counts = Counter(value for value in ids if isinstance(value, str))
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
        unknown = set(selected) - set(counts)
        if unknown:
            global_issues.append(_issue(
                "unknown_selection", "selected_entity_ids",
                "Selection contains an unknown source entity",
            ))
        selected_set = set(selected)
        selected_models = []
        selected_blocked = False
        for index, raw_entity in enumerate(entities):
            source_id = ids[index]
            location = self._location(state, index)
            issues = _raw_entity_issues(raw_entity, **location)
            missing = []
            model = None
            try:
                model = PackageEntity.model_validate(raw_entity)
                inspection = inspect_player_entity(model)
                issues.extend(
                    _issue(issue.code, issue.path, issue.message, **location)
                    for issue in inspection.issues
                )
                missing = list(inspection.missing_fields)
                if not model.valid:
                    issues.append(_issue(
                        "invalid_bundle", "valid", "This definition is marked invalid", **location
                    ))
            except ValidationError as exc:
                issues.extend(_pydantic_issues(exc, **location))
            except (TypeError, ValueError) as exc:
                issues.append(_issue("invalid_entity", None, str(exc), **location))
            if isinstance(source_id, str) and counts[source_id] > 1:
                issues.append(_issue(
                    "duplicate_source_identity", "source_entity_id",
                    "Every row with this source identity is in conflict", **location
                ))
            if state["revision"] == 1:
                issues.extend(
                    deepcopy(issue) for issue in state.get("issues", [])
                    if issue.get("row_number") is not None
                    and issue.get("row_number") == location["row_number"]
                    and issue.get("sheet") == location["sheet"]
                )
            status = "invalid" if issues else ("draft" if missing else "ready")
            is_selected = select_all or source_id in selected_set
            row_reviews.append({
                "entity_index": index, "source_entity_id": source_id,
                **location, "selected": is_selected, "status": status,
                "missing_fields": missing, "issues": issues,
            })
            if is_selected:
                if issues or (missing and not allow_drafts) or model is None:
                    selected_blocked = True
                else:
                    selected_models.append(model)

        # A malformed physical row with no candidate entity cannot silently
        # disappear when the default "all" selection is used.
        for issue in state.get("issues", []):
            covered = any(
                row["row_number"] == issue.get("row_number")
                and row["sheet"] == issue.get("sheet")
                for row in row_reviews
            )
            if (
                issue.get("scope") == "document" or issue.get("row_number") is None
                or (select_all and not covered)
            ):
                global_issues.append(deepcopy(issue))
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
        if not isinstance(command_id, str) or not command_id.strip() or len(command_id) > 128:
            raise PlayerPackageSourceError("invalid_command_id", "A command ID is required")
        if type(expected_revision) is not int or expected_revision < 1:
            raise PlayerPackageSourceError("invalid_revision", "A positive revision is required")
        request = {
            "stage_id": stage_id, "expected_revision": expected_revision,
            "expected_preview_fingerprint": expected_preview_fingerprint,
            "selected_entity_ids": selected_entity_ids,
            "allow_drafts": allow_drafts,
        }
        request_fingerprint = canonical_hash(request)
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            receipt = session.get(PlayerPackagePublicationReceiptModel, command_id)
            if receipt is not None:
                if receipt.request_fingerprint != request_fingerprint:
                    raise PlayerPackageSourceError(
                        "command_reuse", "Command ID was reused with a different request"
                    )
                try:
                    result = json.loads(receipt.payload_json)
                    recorded_document = CanonicalPackageDocument.model_validate(result["document"])
                    if (
                        canonical_hash(result) != receipt.result_fingerprint
                        or result["command_id"] != command_id
                        or result["stage_id"] != stage_id
                        or result["stage_revision"] != expected_revision
                        or result["package_id"] != recorded_document.package_id
                        or result["source_version"] != recorded_document.source_version
                        or result["source_fingerprint"] != recorded_document.source_fingerprint
                    ):
                        raise ValueError("publication receipt fingerprint or identity mismatch")
                except (KeyError, TypeError, ValueError) as exc:
                    raise PlayerPackageSourceError("receipt_corrupt", str(exc)) from exc
                return result
            state = self._stage_in_session(session, stage_id)
            if state["revision"] != expected_revision:
                raise PlayerPackageSourceError("stale_stage", "Staging changed; preview again")
            preview = self._preview_in_session(
                session, state, selected_entity_ids, allow_drafts
            )
            if preview["preview_fingerprint"] != expected_preview_fingerprint:
                raise PlayerPackageSourceError(
                    "stale_preview", "Selection, source history or staging changed; preview again"
                )
            if not preview["can_publish"]:
                raise PlayerPackageSourceError(
                    "publication_blocked", "Selected definitions require correction or explicit Draft consent"
                )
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
                "command_id": command_id, "stage_id": stage_id,
                "stage_revision": expected_revision,
                "package_id": document["package_id"],
                "source_version": document["source_version"],
                "source_fingerprint": preview["source_fingerprint"],
                "selected_entity_ids": preview["selected_entity_ids"],
                "created": created, "document": document,
            }
            session.add(PlayerPackagePublicationReceiptModel(
                command_id=command_id, request_fingerprint=request_fingerprint,
                result_fingerprint=canonical_hash(result), payload_json=_json(result),
            ))
        return deepcopy(result)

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
