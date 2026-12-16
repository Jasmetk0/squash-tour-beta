"""Run Package checks in one cold Saved Revision lineage."""

import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.run_packages import AppliedPackageVersion, RunPackageState
from beta_engine.domain.run_revisions import canonical_json
from beta_engine.infrastructure.db import canonical_text
from beta_engine.infrastructure.db import repositories as db

pytestmark = pytest.mark.pr_critical


def component(name="Příbram" * 3000):
    state = RunPackageState(
        run_id="run",
        branch_id="branch",
        package_versions=(AppliedPackageVersion(
            package_type="World",
            package_id="example",
            source_version=1,
            source_fingerprint="a" * 64,
            provenance={"name": name},
        ),),
    )
    return {"fingerprint": state.fingerprint, "state": state.model_dump(mode="json")}


def read(value, proofs, *, seq=1, run="run", branch="branch", encode=canonical_json):
    model = SimpleNamespace(
        revision_id=f"revision-{seq}", run_id=run, branch_id=branch,
        sequence=seq, parent_revision_id=None, kind="test", payload_schema_version=1,
        content_hash_algorithm="sha256", content_hash="b" * 64, change_summary_json="{}",
        created_at=None,
        payload_json=encode({"content": {"run_package_state": value}, "sibling": seq}),
    )
    return db.SimulationPersistenceRepository._to_branch_saved_revision(
        model, sporting_component_proofs=proofs, validate_native_root=False,
    ).payload


@pytest.fixture
def validations(monkeypatch):
    calls = []
    original = db.load_saved_run_package_state

    def counted(payload, **owner):
        calls.append(owner)
        return original(payload, **owner)

    monkeypatch.setattr(db, "load_saved_run_package_state", counted)
    return calls


def test_reuse_across_distinct_revisions_is_local_and_does_not_share_payloads(validations):
    proofs = {}
    value = component()
    first = read(value, proofs)
    first["content"]["run_package_state"]["state"].clear()
    second = read(value, proofs, seq=2)
    assert second == {"content": {"run_package_state": value}, "sibling": 2}
    assert len(validations) == 1
    read(value, {})
    read(value, None)
    assert len(validations) == 3
    changed = component("Brno" * 6000)
    read(changed, proofs, seq=3)
    read(changed, proofs, seq=4)
    read(value, proofs, seq=5)
    assert len(validations) == 5


@pytest.mark.parametrize("damage", ["state", "fingerprint", "extra", "run", "branch"])
def test_failed_checks_never_become_proofs(damage, validations):
    proofs = {}
    value = component()
    read(value, proofs)
    owner = {}
    if damage == "state":
        value["state"]["package_versions"][0]["provenance"]["name"] += "!"
    elif damage == "fingerprint":
        value["fingerprint"] = "0" * 64
    elif damage == "extra":
        value["unexpected"] = True
    else:
        owner[damage] = "foreign"
    for seq in (2, 3):
        with pytest.raises(db.BranchRevisionStateConflictError, match="Run Package"):
            read(value, proofs, seq=seq, **owner)
    assert len(validations) == 3


def test_unproven_text_and_missing_span_always_revalidate(validations, monkeypatch):
    proofs = {}
    value = component()
    read(value, proofs)
    for seq in (2, 3):
        read(value, proofs, seq=seq, encode=json.dumps)
    assert len(validations) == 3

    # A previous large reference can supply a layout even to small containers.
    # Start with no reference to exercise the missing-span path deterministically.
    monkeypatch.setattr(canonical_text, "PROOFS", canonical_text.CanonicalTextProofs())
    for seq in (4, 5):
        read(component("small"), proofs, seq=seq)
    assert len(validations) == 5
