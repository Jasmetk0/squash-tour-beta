"""Re-review one explicitly pinned, already executed W3 slot after a crash.

This is not a generic Draft recovery mode. It cannot admit a Draw, change an
Entry, resume an unreviewed Run, publish a Save, or discard a journal.
"""

import json
from dataclasses import dataclass

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2IntegrityError,
    draft_link_of,
    sha,
    u_text,
)

_SCHEMA = "gen2_fax_w3_draft_review.v1"
_MAX_BODY_BYTES = 64 * 1024


def fingerprint(run_id, branch_id, head, link):
    return canonical_hash([_SCHEMA, run_id, branch_id, *head, link])


@dataclass(frozen=True)
class ReviewedSlot:
    link: str
    body: bytes

    def request(self):
        try:
            item = json.loads(self.body)
            if set(item) != {"request", "components"} or u_text(item).encode() != self.body:
                raise ValueError("Noncanonical draft")
            request = item["request"]
            command = request["command"]
            if (command["action"] != "next-slot" or command.get("edition_id") is not None
                    or command.get("data") != {} or request.get("explicit_confirmation") is not True):
                raise ValueError("Not a reviewed next slot")
        except (ValueError, KeyError, TypeError) as exc:
            raise G2IntegrityError("Reviewed W3 recovery requires one exact confirmed next slot") from exc
        return request


def pinned_slot(store, run_id, branch_id, head, review):
    """Authenticate and bound the unique owned row; still requires sporting replay."""
    rows = store.db.execute(
        "SELECT branch_id, seq, base_root, parent_link, link, typeof(body), length(body) "
        "FROM l5_drafts LIMIT 2"
    ).fetchall()
    if not rows and review is None:
        return None
    if len(rows) != 1 or review is None:
        raise G2IntegrityError("Reviewed W3 Admin requires a clean Saved source or one pinned W3 slot")
    owner, seq, base, parent, link, kind, size = rows[0]
    if ((owner, seq, base, parent, kind) != (branch_id, 1, head[1], GENESIS, "blob")
            or size < 2 or size > _MAX_BODY_BYTES
            or fingerprint(run_id, branch_id, head, link) != review):
        raise G2IntegrityError("The W3 working draft does not match the operator review")
    (body,) = store.db.execute(
        "SELECT CASE WHEN length(body) <= ? THEN body END FROM l5_drafts "
        "WHERE branch_id=? AND seq=? AND base_root=? AND parent_link=? AND link=?",
        (_MAX_BODY_BYTES, branch_id, seq, base, parent, link),
    ).fetchone() or (None,)
    if (not isinstance(body, bytes) or len(body) != size
            or draft_link_of(run_id, branch_id, base, parent, seq, sha(body)) != link):
        raise G2IntegrityError("The reviewed W3 draft journal changed or does not bind its exact bytes")
    result = ReviewedSlot(link, body)
    result.request()
    return result


def view(runtime):
    """Redacted proof published only for an active locally owned, journaled slot."""
    if len(runtime.pending) != 1:
        return None
    (request, _), = runtime.pending
    command = request.get("command", {})
    if command.get("action") != "next-slot" or runtime.draft_link == GENESIS:
        return None
    return {
        "schema_version": _SCHEMA,
        "saved_head_revision_id": runtime.head_id,
        "fingerprint": fingerprint(
            runtime.run_id, runtime.pointer_id, (runtime.head_id, runtime.head_root), runtime.draft_link,
        ),
    }
