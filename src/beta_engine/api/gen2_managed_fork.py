"""Authenticated branch directory and deliberately reviewed native Tour Fork."""

from contextlib import closing

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from beta_engine.api.gen2_admin import _inspection_version
from beta_engine.domain.run_branches import (
    BRANCH_DISPLAY_NAME_MAX_LENGTH,
    normalize_branch_display_name,
)
from beta_engine.domain.run_containers import INITIAL_BRANCH_DISPLAY_NAME
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import (
    COMPACT_SNAPSHOT_BASE,
    NATIVE_CREATION,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

ID = r"^[A-Za-z0-9_-]{1,128}$"


class ForkCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command_id: str = Field(strict=True, pattern=ID)
    display_name: str = Field(strict=True, min_length=1, max_length=BRANCH_DISPLAY_NAME_MAX_LENGTH)
    target_revision_id: str = Field(strict=True, pattern=ID)


class ForkCommit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: ForkCommand
    expected_preview_fingerprint: str = Field(strict=True, pattern=r"^[a-f0-9]{64}$")
    explicit_confirmation: StrictBool


def _owned_lineage(store, run_id, primary_branch, branch_id):
    values = store.authenticated_lineage(run_id, branch_id)
    if values[-1][2]["kind"] not in (NATIVE_CREATION, COMPACT_SNAPSHOT_BASE) or values[-1][2]["branch_id"] != primary_branch:
        raise G2IntegrityError("Branch is not rooted in the registered native opening")
    return values


def _sporting_run_id(opened) -> str:
    return getattr(opened, "sporting_run_id", None) or opened.run.run_id


def branch_verified(opened, branch_id):
    primary = opened.run.branch_id
    if branch_id == primary:
        return True
    sporting_run_id = _sporting_run_id(opened)
    with closing(L5Store.inspection_reader(opened.path, sporting_run_id, opened.file_identity)) as store:
        store.db.execute("BEGIN")
        if not store.db.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (branch_id,)).fetchone():
            return False
        _owned_lineage(store, sporting_run_id, primary, branch_id)
        store.assert_same_file()
    return True


def directory(opened):
    local_run_id, sporting_run_id, primary = opened.run.run_id, _sporting_run_id(opened), opened.run.branch_id
    with closing(L5Store.inspection_reader(opened.path, sporting_run_id, opened.file_identity)) as store:
        store.db.execute("BEGIN")  # one read snapshot, not mutable catalogue branch metadata
        authorized = []
        pointers = store.db.execute("SELECT branch_id FROM l5_branches ORDER BY branch_id").fetchall()
        for (branch,) in pointers:
            chain = _owned_lineage(store, sporting_run_id, primary, branch)
            if branch == primary:
                name, parent, target = INITIAL_BRANCH_DISPLAY_NAME, None, None
            else:
                origin = next((h for _, _, h in reversed(chain)
                               if h["branch_id"] == branch and h["kind"] == "g2_ledger_fork"), None)
                if origin is None:
                    raise G2IntegrityError("Fork origin is missing")
                name = normalize_branch_display_name(origin["change_summary"]["display_name"])
                parent, target = origin["fork"]["source_pointer"], origin["parent_revision_id"]
                if receipt := origin["change_summary"].get("managed_fork_receipt"):
                    reviewed_pointer = receipt["reviewed_pointer"]
                    reviewed_chain = _owned_lineage(store, sporting_run_id, primary, reviewed_pointer)
                    if reviewed_pointer == branch or not any(
                        (rid, root) == (target, origin["parent_root"]) for rid, root, _ in reviewed_chain
                    ):
                        raise G2IntegrityError("Reviewed Fork origin is not in its immediate source Branch")
                    # The physical edge stays bound to the target revision's
                    # actual owner. Product provenance records the immediate
                    # reviewed Branch even when it selected a shared ancestor.
                    parent = reviewed_pointer
            authorized.append({
                "branch_id": branch, "display_name": name, "parent_branch_id": parent,
                "from_revision_id": target, "saved_head_revision_id": chain[0][0],
            })
        store.assert_same_file()
    return {"run_id": local_run_id, "primary_branch_id": primary,
            "branches": sorted(authorized, key=lambda row: (row["branch_id"] != primary, row["branch_id"]))}


def _command(command):
    return command.model_copy(update={"display_name": normalize_branch_display_name(command.display_name)})


def _identities(runtime, command):
    intent = canonical_hash([runtime.run_id, runtime.pointer_id, command.command_id])
    return f"fork-{intent[:32]}", f"fork-saved-{intent[:32]}"


def review(runtime, primary, command):
    command = _command(command)
    version = _inspection_version(runtime)
    if runtime.pending or runtime.sink.pending:
        raise G2ConflictError("Save the Working Draft before reviewing a Fork")
    chain = _owned_lineage(runtime.store, runtime.run_id, primary, runtime.pointer_id)
    target = next(((rid, root, h) for rid, root, h in chain if rid == command.target_revision_id), None)
    if target is None:
        raise G2ConflictError("Fork target is outside the authenticated Saved lineage")
    revision_id, root, header = target
    week = runtime.store.get_json(header["components"][TOUR_KEY])["frame"]["week"]
    if version != _inspection_version(runtime) or chain[0][:2] != (runtime.head_id, runtime.head_root):
        raise G2ConflictError("Saved source changed during Fork review")
    pointer, _ = _identities(runtime, command)
    command_json = command.model_dump(mode="json")
    proof = canonical_hash(["managed_tour_fork.v1", runtime.run_id, runtime.pointer_id, runtime.head_id,
                            runtime.head_root, runtime.draft_version, pointer, command_json, root])
    return {
        "schema_version": "gen2_managed_fork_preview.v1", "run_id": runtime.run_id,
        "branch_id": runtime.pointer_id, "command": command_json, "new_branch_id": pointer,
        "target_saved_revision": {"revision_id": revision_id, "root": root, "week": week},
        "preview_fingerprint": proof,
    }, version


def _result(run_id, branch, revision, root):
    return {"schema_version": "gen2_managed_fork_receipt.v1", "run_id": run_id,
            "branch_id": branch, "revision_id": revision, "root": root}


def previous_receipt(runtime, commit):
    """Return only a verifiable immutable exact command receipt; never mutate."""
    if not commit.explicit_confirmation:
        raise G2ConflictError("Fork requires explicit confirmation")
    command = _command(commit.command)
    pointer, revision = _identities(runtime, command)
    root = runtime.store.revision_root(revision)
    if root is None:
        return None
    header = runtime.store.read_header(runtime.run_id, revision, root)
    expected = {"command": command.model_dump(mode="json"), "review": commit.expected_preview_fingerprint,
                "reviewed_pointer": runtime.pointer_id}
    if (header["branch_id"] != pointer or header["kind"] != "g2_ledger_fork" or
            header["change_summary"].get("managed_fork_receipt") != expected):
        raise G2ConflictError("Fork command identity conflicts with an earlier review")
    chain = runtime.store.authenticated_lineage(runtime.run_id, pointer)
    if (revision, root) not in [row[:2] for row in chain]:
        raise G2IntegrityError("Prior Fork receipt is detached from its authenticated branch")
    return _result(runtime.run_id, pointer, revision, root)


def execute(runtime, primary, commit):
    if (prior := previous_receipt(runtime, commit)) is not None:
        return prior
    checked, version = review(runtime, primary, commit.command)
    if checked["preview_fingerprint"] != commit.expected_preview_fingerprint:
        raise G2ConflictError("Fork review changed; inspect it again")
    target = checked["target_saved_revision"]
    pointer, revision = _identities(runtime, commit.command)
    fork = runtime.fork(
        pointer, revision, display_name=checked["command"]["display_name"],
        target_saved=(target["revision_id"], target["root"]), reviewed_version=version,
        managed_receipt={"command": checked["command"], "review": checked["preview_fingerprint"],
                         "reviewed_pointer": runtime.pointer_id},
    )
    return _result(runtime.run_id, pointer, revision, fork["root"])
