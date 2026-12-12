"""Reviewed changes to provisional Main choices in the internal FAX experiment.

A change may affect only an earlier submission for this closing week. Signed
submission evidence remains in the Run and in the first Tour entry history.
No confirmed withdrawal, auto-selection, WC substitution or sanction here.
"""

from collections import defaultdict


def active_applications(calendar, commands, submissions):
    """Rebuild the active candidates from signed decisions at every field cut."""
    removed = defaultdict(list)
    by_id = {s.application_id: s for s in submissions}
    for week, command in commands.items():
        if "fax-close-main" not in calendar.operations(week):
            continue
        data = command.data["fax-close-main"] if command.action == "fax-window" else command.data
        if "retract_main" not in data:
            continue
        refs = data["retract_main"]
        if not calendar.overlap or type(refs) is not dict or not refs:
            raise ValueError("Expected explicit references to provisional Main applications")
        targets = calendar.ids(week + 6)
        for key in sorted(refs):
            row = by_id.get(key)
            if (not row or row.event_id not in targets or row.entry_window != "main"
                    or row.submission_week.season_index != 0 or row.submission_week.week != week - 1
                    or row.validation_authority_id != f"fax-w{week - 1}" or row.fingerprint != refs[key]):
                raise ValueError("Retraction needs the exact earlier Main application for this cut")
            removed[row.event_id].append({
                "event_id": row.event_id, "player_id": row.player_id,
                "application_id": key, "fingerprint": row.fingerprint,
            })
    if not removed:
        return submissions, {}
    hidden = {item["application_id"] for group in removed.values() for item in group}
    return tuple(s for s in submissions if s.application_id not in hidden), dict(removed)


def main_review(events, ids):
    """Surface overlapping direct places. The operator decides what to change."""
    choices, retracted = defaultdict(list), []
    for eid in sorted(ids):
        cut = events[eid]
        retracted.extend(cut.get("retracted_main", ()))
        for pid in cut["direct"]:
            choices[pid].append(eid)
    conflicts = {pid: group for pid, group in sorted(choices.items()) if len(group) > 1}
    review = {}
    if conflicts:
        review["multiple_direct"] = conflicts
    if retracted:
        review["retracted_main"] = retracted
    return review
