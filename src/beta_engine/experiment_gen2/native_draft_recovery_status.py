"""Small redacted Managed Admin projection of this process's native open."""

REQUIRES_REVIEW = "Working Draft recovery requires review before writing"


def native_draft_recovery_rejected(runtime):
    return (getattr(runtime, "recovery_saved_identity", None) == (runtime.head_id, runtime.head_root)
            and (getattr(runtime, "recovery", None) or {}).get("status") == "rejected")


def admin_draft_recovery_status(runtime, view):
    recovery = getattr(runtime, "recovery", None)
    if not recovery or getattr(runtime, "recovery_saved_identity", None) != (runtime.head_id, runtime.head_root):
        return None
    status, entries = recovery.get("status"), recovery.get("entries")
    if type(entries) is not int or entries < 1:
        return None
    if status == "recovered" and view["saved"] is False and len(runtime.pending) >= entries:
        outcome = "verified_working_draft"
    elif status == "rejected" and not runtime.pending:
        outcome = "journal_requires_review"
    else:
        return None
    # Deliberately omit the raw exception, request and journal contents.
    return {"schema_version": "gen2_admin_draft_recovery.v1", "status": outcome, "entries": entries,
            "saved_head_revision_id": runtime.head_id}
