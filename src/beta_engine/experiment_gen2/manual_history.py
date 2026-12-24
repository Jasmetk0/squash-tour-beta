"""Signed history controls for the no-Tour manual L5 authority.

A fork uses an L5 pointer envelope, not another public Saved revision; the
original sporting payload and historical commands remain shared. A restore
appends a public Saved revision that references the prior authenticated state.
"""

from typing import Annotated

from pydantic import Field, StrictBool

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_branches import (
    BRANCH_DISPLAY_NAME_MAX_LENGTH,
    first_available_timeline_name,
    normalize_branch_display_name,
)
from beta_engine.domain.run_containers import INITIAL_BRANCH_DISPLAY_NAME
from beta_engine.experiment_gen2.l5store import EMPTY_CREATION, EMPTY_SCHEMA
from beta_engine.experiment_gen2.ledger import (
    G2ConflictError,
    G2IntegrityError,
    sha,
    u_text,
)

ID = r"^[A-Za-z0-9._-]{1,128}$"
DIGEST = r"^[a-f0-9]{64}$"
FORK = "g2_ledger_fork"
RESTORE = "g2_l5_manual_restore"


class ManualForkCommand(FrozenInput):
    command_id: str = Field(pattern=ID)
    target_revision_id: str = Field(pattern=ID)
    display_name: str = Field(min_length=1, max_length=BRANCH_DISPLAY_NAME_MAX_LENGTH)


class ManualForkCommit(FrozenInput):
    command: ManualForkCommand
    expected_preview_fingerprint: str = Field(pattern=DIGEST)
    explicit_confirmation: StrictBool


class _ForkReceipt(FrozenInput):
    command: ManualForkCommand
    source_head: tuple[Annotated[str, Field(pattern=ID)], Annotated[str, Field(pattern=DIGEST)]]
    reviewed_pointer: str = Field(pattern=ID)
    review: str = Field(pattern=DIGEST)


class ManualRestoreCommit(FrozenInput):
    command_id: str = Field(pattern=ID)
    expected_review_fingerprint: str = Field(pattern=DIGEST)
    explicit_confirmation: StrictBool


def digest(value):
    return sha(u_text(value))


def normalized(command):
    return command.model_copy(update={"display_name": normalize_branch_display_name(command.display_name)})


def fork_ids(run, branch, command_id):
    identity = digest(["manual_fork.v1", run, branch, command_id])[:32]
    return f"manual-branch-{identity}", f"manual-fork-binding-{identity}"


def restore_id(run, branch, command_id):
    return f"manual-restored-{digest(['manual_restore.v1', run, branch, command_id])[:32]}"


def fork_proof(run, branch, head, target, command):
    return digest(["manual_fork.v1", run, branch, head, target, command])


def restore_proof(run, branch, head, target):
    return digest(["manual_restore.v1", run, branch, head, target])


def fork_header(run, reviewed_branch, source_head, target, command):
    target_id, root, source = target
    command = normalized(command)
    branch, revision = fork_ids(run, reviewed_branch, command.command_id)
    command_json = command.model_dump(mode="json")
    owner = source["branch_id"]
    return {
        **source, "branch_id": branch, "revision_id": revision, "sequence": 1,
        "kind": FORK, "parent_revision_id": target_id, "parent_root": root, "steps": [],
        "fork": {"sporting_branch_id": source["sporting_branch_id"], "source_pointer": owner},
        "change_summary": {
            "display_name": command.display_name, "forked_from_pointer": owner,
            "forked_from_revision_id": target_id, "manual_fork_receipt": {
                "command": command_json, "source_head": list(source_head), "reviewed_pointer": reviewed_branch,
                "review": fork_proof(run, reviewed_branch, source_head, (target_id, root), command_json),
            },
        },
    }


def manual_lineage(store, run, primary, branch):
    chain = store.authenticated_lineage(run, branch)
    root = chain[-1][2]
    if root["kind"] != EMPTY_CREATION or root["branch_id"] != primary:
        raise G2IntegrityError("Branch is not rooted in the registered native manual opening")
    return chain


def verify_fork(store, run, primary, row, target):
    _, root, header = row
    try:
        receipt = header["change_summary"]["manual_fork_receipt"]
        accepted = _ForkReceipt.model_validate_json(u_text(receipt))
        command = accepted.command
        reviewed = accepted.reviewed_pointer
        source_head = accepted.source_head
        if command.target_revision_id != target[0] or reviewed == header["branch_id"]:
            raise G2IntegrityError("Manual Fork has a foreign reviewed source")
        source = manual_lineage(store, run, primary, reviewed)
        first = next(i for i, item in enumerate(source) if item[:2] == source_head)
        if not any(item[:2] == target[:2] for item in source[first:]):
            raise G2IntegrityError("Manual Fork target was not reachable at the reviewed source")
        expected = fork_header(run, reviewed, source_head, target, command)
        if expected != header or root != digest(expected):
            raise G2IntegrityError("Manual Fork differs from its authenticated reviewed source")
        return receipt
    except (KeyError, TypeError, StopIteration, ValueError) as exc:
        raise G2IntegrityError("Invalid authenticated manual Fork provenance") from exc


def visible_chain(chain):
    """Hide pointer envelopes: a new branch's first Saved head is the shared source."""
    return [item for item in chain if item[2]["kind"] != FORK]


def public_history(chain, branch):
    entries, parent = [], (None, None)
    for number, (rid, root, header) in enumerate(reversed(visible_chain(chain)), 1):
        entries.append({
            "revision_id": rid, "root": root, "kind": header["kind"], "revision_branch_id": header["branch_id"],
            "parent_revision_id": parent[0], "parent_root": parent[1], "sequence": number,
            "is_shared_revision": header["branch_id"] != branch, "is_branch_head": False,
        })
        parent = rid, root
    entries[-1]["is_branch_head"] = True
    return entries


def directory(store, run, primary):
    branches = []
    names = set()
    for (branch,) in store.db.execute("SELECT branch_id FROM l5_branches ORDER BY branch_id"):
        chain = manual_lineage(store, run, primary, branch)
        if branch == primary:
            name, source, target = INITIAL_BRANCH_DISPLAY_NAME, None, None
        else:
            origins = [(i, row) for i, row in enumerate(chain)
                       if row[2]["branch_id"] == branch and row[2]["kind"] == FORK]
            if len(origins) != 1:
                raise G2IntegrityError("Missing native manual Fork binding")
            index, origin = origins[0]
            receipt = verify_fork(store, run, primary, origin, chain[index + 1])
            name = receipt["command"]["display_name"]
            source, target = receipt["reviewed_pointer"], receipt["command"]["target_revision_id"]
        if name in names:
            raise G2IntegrityError("Native manual Branch directory has duplicate names")
        names.add(name)
        branches.append({
            "branch_id": branch, "display_name": name, "parent_branch_id": source,
            "from_revision_id": target, "saved_head_revision_id": visible_chain(chain)[0][0],
        })
    return {"run_id": run, "primary_branch_id": primary, "suggested_display_name": first_available_timeline_name(names),
            "branches": sorted(branches, key=lambda row: (row["branch_id"] != primary, row["branch_id"]))}


def ensure_new_name(store, run, primary, command):
    if command.display_name in {row["display_name"] for row in directory(store, run, primary)["branches"]}:
        raise G2ConflictError("That exact Branch name is already in use")


def restore_header(run, branch, previous, target, previous_saved, command_id, viewer):
    before_id, before_root, parent = previous
    target_id, target_root, source = target
    revision = restore_id(run, branch, command_id)
    checkpoint = {
        "schema_version": "gen2.manual_safety_checkpoint.v1", "kind": "pre_restore_saved_revision",
        "run_id": run, "branch_id": branch, "saved_revision_id": previous_saved[0],
        "root": previous_saved[1], "restore_saved_revision_id": revision,
    }
    checkpoint_root = digest(checkpoint)
    audit = {"kind": RESTORE, "command_id": command_id, "previous_head_revision_id": before_id,
             "target_saved_revision_id": target_id, "target_saved_root": target_root,
             "review": restore_proof(run, branch, (before_id, before_root), (target_id, target_root)),
             "safety_checkpoint_root": checkpoint_root, "viewer_branch_id": viewer}
    return {
        **source, "payload_schema_version": EMPTY_SCHEMA, "branch_id": branch, "revision_id": revision,
        "sequence": parent["sequence"] + 1, "kind": RESTORE, "parent_revision_id": before_id,
        "parent_root": before_root, "steps": [], "change_summary": audit,
    }, checkpoint


def validate_restore(store, run, row, previous, target, previous_saved, viewer):
    _, root, header = row
    try:
        change = header["change_summary"]
        command = ManualRestoreCommit.model_validate({
            "command_id": change["command_id"], "expected_review_fingerprint": change["review"],
            "explicit_confirmation": True,
        })
        if target[:2] == previous_saved:
            raise G2IntegrityError("Manual Restore did not select an earlier visible Saved revision")
        expected, checkpoint = restore_header(
            run, header["branch_id"], previous, target, previous_saved, command.command_id, viewer,
        )
        if (header != expected or root != digest(expected)
                or store.get_blob(digest(checkpoint)) != u_text(checkpoint)):
            raise G2IntegrityError("Manual Restore differs from its authenticated target and safety checkpoint")
    except (KeyError, TypeError, ValueError) as exc:
        raise G2IntegrityError("Invalid authenticated manual Restore provenance") from exc
