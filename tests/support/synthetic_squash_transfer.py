"""Test-only transfer of exact, unmodified leaves of a verified Saved revision."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, PackageType
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.application.test_run_package_review_acceptance import _ids
from tests.support.synthetic_squash_packages import (
    CATEGORY, CLOCK, PLAN, POINTS, RULES, SERIES, WORLD, season_setup,
)
from tests.support.synthetic_squash_season import get, historical_packages, package_confirmation, post
from tests.support.synthetic_squash_updates import award, second_setup


@dataclass(frozen=True)
class Endpoint:
    run: str
    branch: str

    def packages(self, server):
        return f"{server.base_url}/admin/runs/{self.run}/branches/{self.branch}/packages"

    def review(self, server, document):
        source = {"document": document.model_dump(mode="json")}
        return post(self.packages(server) + "/preview", source, 200)

    def save(self, server, review, **options):
        request = package_confirmation(
            {"document": review["document"]}, review, review["preview_fingerprint"],
        )
        applied = post(self.packages(server) + "/confirm", {**request, **options}, 200)
        assert not applied["already_applied"]
        url = f"{server.base_url}/run-containers/{self.run}/branches/{self.branch}"
        saved = post(url + "/working-draft/save", {"expected_draft_version": applied["draft_version"]})
        assert get(self.packages(server))["fingerprint"] == applied["state_fingerprint"]
        return saved["saved_revision"]["revision_id"]


ORIGIN = Endpoint("origin", "home")
DESTINATION = Endpoint("run", "branch")
ORDER = (PLAN.package, SERIES.package, CATEGORY.package, RULES.package, POINTS.package, WORLD)


def create_origin(server):
    repo = server.app.state.runtime.repository
    RunContainerCreationService(repo, _ids(ORIGIN.run, ORIGIN.branch, "a0", "a-draft")).create_empty_run(
        display_name="Synthetic author", calendar=CLOCK,
    )


def origin_snapshot(server, revision_id):
    repo = server.app.state.runtime.repository
    assert repo.verify_branch_saved_revision_hash(revision_id=revision_id)
    revision = repo.get_branch_saved_revision(revision_id=revision_id)
    state = load_saved_run_package_state(revision.payload, run_id=ORIGIN.run, branch_id=ORIGIN.branch)
    assert state
    return state


def _original(entity):
    if entity.content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError("Local change requires a separate authored copy")
    return PackageEntity(
        source_entity_id=entity.source_entity_id, entity_kind=entity.entity_kind,
        entity_schema_version=entity.entity_schema_version, scope=entity.scope,
        payload=entity.payload, references=entity.references,
    )


def _leaf_record(state, package, version):
    record = next((v for v in state.package_versions
                   if (v.package_id, v.source_version) == (package, version)), None)
    if record is None or record.package_type == PackageType.SETUP:
        raise ValueError("Select one known leaf version")
    return record


def recover_leaf(state, package, version):
    """No Setup expansion, lookup in a registry, reordering or dependency completion."""
    record = _leaf_record(state, package, version)
    members = tuple(_original(e) for e in state.entities
                    if (e.source_package_id, e.source_package_version) == (package, version))
    doc = CanonicalPackageDocument(
        package_type=record.package_type, package_id=package, source_version=version,
        parent_source_fingerprint=record.parent_source_fingerprint,
        explicit_scope=record.document_explicit_scope, provenance=record.provenance, entities=members,
    )
    if not members or doc.source_fingerprint != record.source_fingerprint:
        raise ValueError("Cannot reproduce the exact source from this revision")
    return doc


@dataclass(frozen=True)
class Transfer:
    path: Path
    digest: str
    fingerprint: str

    def read(self):
        raw = self.path.read_bytes()
        if sha256(raw).hexdigest() != self.digest:
            raise ValueError("Transfer byte mismatch")
        document = CanonicalPackageDocument.model_validate_json(raw)
        if document.source_fingerprint != self.fingerprint:
            raise ValueError("Unexpected source fingerprint")
        return document


def write_leaf(path, document):
    if document.package_type == PackageType.SETUP:
        raise ValueError("Only standalone documents")
    raw = document.model_dump_json().encode("utf-8")
    with path.open("xb") as stream:
        stream.write(raw)
    return Transfer(path, sha256(raw).hexdigest(), document.source_fingerprint)


def export_six(server, folder):
    create_origin(server)
    first = season_setup()
    second = second_setup(first)
    initial = ORIGIN.save(server, ORIGIN.review(server, first))
    head = ORIGIN.save(server, ORIGIN.review(server, second))
    state = origin_snapshot(server, head)
    assert len(state.package_versions) == 11
    assert state.fingerprint == get(ORIGIN.packages(server))["fingerprint"]
    expected = {d.package_id: d for d in second.children}
    assert set(expected) == set(ORDER)
    transfers = {}
    for index, key in enumerate(ORDER):
        doc = recover_leaf(state, key, expected[key].source_version)
        assert doc == expected[key]
        transfers[key] = write_leaf(folder / f"part-{index}.json", doc)
    earlier = recover_leaf(origin_snapshot(server, initial), POINTS.package, 1)
    assert earlier.source_fingerprint == expected[POINTS.package].parent_source_fingerprint
    return transfers, state


def already_imported(server, state, document):
    """A read-only path. A fresh Confirm may append a command receipt even for a no-op."""
    review = DESTINATION.review(server, document)
    assert review["current_state_fingerprint"] == state.fingerprint
    assert not any(review[k] for k in ("invalid", "conflicts", "updates", "additions", "unresolved"))
    assert sorted(review["unchanged"]) == sorted(
        f"{document.package_id}/{e.source_entity_id}" for e in document.entities
    )
    assert recover_leaf(state, document.package_id, document.source_version) == document


def authored_points(server, head):
    """Explicit, single-entity synthetic copy. Run IDs occur only in provenance."""
    state = historical_packages(server, head)
    local = award(state)
    assert local.provenance == "manual" and not local.references
    origin = {
        "synthetic": True, "run_id": state.run_id, "branch_id": state.branch_id,
        "revision_id": head, "run_local_id": local.run_local_id,
        "original_package": local.source_package_id, "original_entity": local.source_entity_id,
        "original_fingerprint": local.source_package_fingerprint,
    }
    entity = PackageEntity(
        source_entity_id="opening-awards", entity_kind=local.entity_kind,
        entity_schema_version=local.entity_schema_version, scope=local.scope, payload=local.payload,
    )
    return CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="synthetic_local_points", source_version=1,
        provenance=origin, explicit_scope=(local.scope,), entities=(entity,),
    )
