"""Reproduce the Saved Finals field from every frozen Race offer and decision."""

from collections import defaultdict

from beta_engine.domain.finals import (
    WorldTourFinalsReplacementAuthority,
    decide_race_replacement,
    initial_effective_participant_state,
    preview_race_replacement,
)


def _histories_by_result(rows):
    by_vacancy = defaultdict(list)
    for row in sorted(rows, key=lambda item: item["sequence"]):
        authority = WorldTourFinalsReplacementAuthority.model_validate_json(row["payload_json"])
        history = by_vacancy[authority.vacancy_id]
        if row["vacancy_id"] != authority.vacancy_id or row["sequence"] != len(history) + 1:
            raise ValueError("Saved Finals vacancy sequence is incomplete")
        history.append(authority)

    by_result = {}
    for history in by_vacancy.values():
        last = history[-1]
        if last.status != "accepted":
            raise ValueError("Saved Finals Draw has an unresolved participant replacement")
        target = last.resulting_effective_state_fingerprint
        if target in by_result:
            raise ValueError("Multiple Finals vacancies claim the same field")
        by_result[target] = history
    return by_result


def _replay_vacancy(race, selection, current, history):
    first, *steps = history
    offer = preview_race_replacement(
        race=race, selection=selection, effective=current,
        withdrawn_player_id=first.withdrawn_player_id, withdrawal_reason=first.withdrawal_reason,
        vacancy_id=first.vacancy_id, command_id=first.command_id,
    )
    if offer != first:
        raise ValueError("Saved Finals first offer differs from the frozen Race")
    outcome = None
    for recorded in steps:
        if not recorded.decisions or outcome is not None:
            raise ValueError("Missing or repeated Finals replacement decision")
        offer, outcome = decide_race_replacement(
            preview=offer, race=race, selection=selection, effective=current,
            decision="accept" if recorded.decisions[-1].decision == "accepted" else "decline",
            command_id=recorded.command_id,
        )
        if offer != recorded:
            raise ValueError("Saved Finals replacement decision does not replay")
    return outcome


def verify_replacements(race, selection, states, offers):
    """The ordinary slot loader has already verified row identities and hashes."""
    histories = _histories_by_result(offers)
    expected = {state.fingerprint for state in states[1:]}
    if set(histories) != expected or len(expected) != len(states[1:]):
        raise ValueError("Saved Finals field lacks accepted replacement evidence")
    if not states:
        return
    initial = initial_effective_participant_state(selection, command_id=states[0].created_by_command_id)
    if initial != states[0]:
        raise ValueError("Saved Finals initial field differs from participant selection")
    for previous, current in zip(states, states[1:]):
        if _replay_vacancy(race, selection, previous, histories[current.fingerprint]) != current:
            raise ValueError("Saved Finals accepted replacement differs from the next field")
