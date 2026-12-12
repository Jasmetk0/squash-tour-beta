"""One reviewed pre-draw change after the Q list is known, before WC allocation.

Internal opt-in calendar only. The original Direct list, active applications
and ranking are inputs. Do not silently drop a Direct and rerun Main entry.
"""

from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver


def check_withdrawals(data, events):
    groups = data["withdraw_direct"]
    if (type(groups) is not dict or not groups or not set(groups) <= set(events)
            or any(type(cases) is not dict or not cases for cases in groups.values())):
        raise ValueError("Expected withdrawals for a nonempty subset of the current events")


def direct_ids(refs, entrants, direct):
    applications = {s.application_id: s for s in entrants if s.entry_window == "main"}
    result = []
    for key in sorted(refs):
        row = applications.get(key)
        if not row or row.player_id not in direct or row.fingerprint != refs[key]:
            raise ValueError("Withdrawal needs the exact active application of a Direct player")
        result.append(row.player_id)
    return tuple(sorted(result))


def repair(binding, initial, entrants, refs):
    leaving = direct_ids(refs, entrants, initial.direct_main_player_ids)
    updated = TournamentEntryFieldResolver.repair_pre_draw(
        authority=binding, applications=[s.to_entry_field_application() for s in entrants],
        previous=initial, withdrawn_player_ids=leaving,
    )
    promoted = [pid for pid in updated.direct_main_player_ids if pid not in initial.direct_main_player_ids]
    added = [pid for pid in updated.qualification_player_ids if pid not in initial.qualification_player_ids]
    if (not leaving or len(promoted) != len(leaving) or len(added) != len(leaving)
            or updated.base_field_fingerprint != initial.fingerprint
            or updated.ranking_snapshot_fingerprint != initial.ranking_snapshot_fingerprint):
        raise ValueError("This FAX experiment requires a full pre-draw replacement chain")
    return updated, {
        "initial": initial.fingerprint, "effective": updated.fingerprint,
        "ranking": updated.ranking_snapshot_fingerprint, "withdrawn": list(leaving),
        "promoted": promoted, "into_qualification": added,
    }


def repair_review(events, ids):
    return {eid: events[eid]["repair"] for eid in sorted(ids) if "repair" in events[eid]}
