"""Read-only answer to "did my Save take effect?" after a lost reply.

A calendar Tour Save carries no request identity. When its HTTP reply is lost
(process killed after COMMIT, network failure), repeating it is safe - it
fails closed with a draft-version conflict and never creates a second Saved
Revision - but the Admin cannot tell whether the first attempt succeeded.

The exact Save request (expected draft version, expected Tour fingerprint) is
compared with the current authoritative inspection:

* ``not_saved``  - the working draft still has the expected version: nothing
  was committed, the identical Save may be sent again;
* ``saved``      - the draft moved on, the working state equals the Saved
  head and that head carries exactly the expected Tour fingerprint: the Save
  (or an identical one) committed; do not send it again;
* ``superseded`` - the state changed in another way; reload before deciding.

No write, no retry, no new contract for Save itself.
"""

from __future__ import annotations

SCHEMA_VERSION = "calendar_tour_save_status.v1"


def save_status(view: dict, *, expected_draft_version: int, expected_calendar_tour_fingerprint: str) -> dict:
    draft_version = view["draft_version"]
    if draft_version == expected_draft_version:
        status = "not_saved"
    elif view["saved"] and view["tour_fingerprint"] == expected_calendar_tour_fingerprint:
        status = "saved"
    else:
        status = "superseded"
    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "run_id": view["run_id"],
        "branch_id": view["branch_id"],
        "expected_draft_version": expected_draft_version,
        "expected_calendar_tour_fingerprint": expected_calendar_tour_fingerprint,
        "draft_version": draft_version,
        "saved_head_revision_id": view["saved_head_revision_id"] if status == "saved" else None,
        "tour_fingerprint": view["tour_fingerprint"],
    }
