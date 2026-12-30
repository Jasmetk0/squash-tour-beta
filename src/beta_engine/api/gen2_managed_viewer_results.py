"""Public scores of actual accepted matches in one completed native Edition."""

from contextlib import closing

from beta_engine.api.gen2_managed_history import _played
from beta_engine.api.gen2_managed_viewer import (
    _names,
    _page,
    _parse_options,
    _saved_view,
    viewer_publication,
)
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2 import history_lookup, saved_reader, sealed_matches
from beta_engine.experiment_gen2.edition_inspection import sporting_scope
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _event_model

_MAX_SCORES = 8


def parse_edition_score_options(params):
    options = _parse_options(params, entries=True)
    if options["edition_id"] is None or options.get("limit", _MAX_SCORES) > _MAX_SCORES:
        raise ValueError("A published Viewer Edition and bounded score page are required")
    return options


def _public_games(result, a, b):
    # No fabricated zero, even for an inconsistent old envelope or a
    # nonstandard termination whose score cannot establish two players.
    scores = result.sets_won
    if a == b or set(scores) != {a, b} or any(type(value) is not int or value < 0 for value in scores.values()):
        raise G2IntegrityError("Confirmed match lacks two exact public game totals")
    return scores[a], scores[b]


def _actual_slots(probe, edition_id, expected):
    """Use only the owning GlobalSlot's recorded position and accepted matches."""
    accepted = {}

    def add(event):
        if not isinstance(event, GlobalSlot):
            return
        for match in event.accepted:
            mid = match.match_id
            if mid in expected:
                history_lookup.owned(probe, event)
                if history_lookup.owned(probe, match).week != event.week or mid in accepted:
                    raise G2IntegrityError("Conflicting Saved Viewer match slot")
                summary = expected[mid]
                result = match.result
                a, b, winner = result.player_a_id, result.player_b_id, result.winner_player_id
                frozen = next((row for row in event.scheduled
                               if row.match_id == mid and row.edition_id == edition_id), None)
                if ((a, b, winner) != (summary["player_a_id"], summary["player_b_id"], summary["winner_player_id"])
                        or winner not in (a, b) or frozen is None or {a, b} != {p.player_id for p in frozen.projections}):
                    raise G2IntegrityError("Played slot does not reproduce the confirmed Edition match")
                games_a, games_b = _public_games(result, a, b)
                accepted[mid] = {
                    "season_index": event.week.season_index, "week": event.week.week, "slot": event.number,
                    "player_a_id": a, "player_b_id": b, "winner_player_id": winner,
                    "games_a": games_a, "games_b": games_b,
                    "retired": result.termination_reason == "RETIREMENT",
                }

    for event in probe.cp.events:
        add(event)
    seen = set()
    for mid in expected:
        if mid in accepted:
            continue
        segment = probe._segment_element("cp.events", "match:" + mid)
        if segment is None:
            raise G2IntegrityError("Missing authenticated slot for a confirmed match")
        digests = [digest for digest in segment["elements"] if digest not in seen]
        seen.update(digests)
        sealed = saved_reader.enabled() and sealed_matches.mode() == "1"
        if sealed:
            digests = [digest for digest in digests if sealed_matches.may_concern(digest, (edition_id,))]
        with sporting_scope(probe), closing(history_lookup.read_all(probe.sink, digests)) as texts:
            for text in texts:
                # Every event read is authenticated. The kept reader decodes only those that name a shown match.
                if saved_reader.enabled():
                    if not history_lookup._names(text, expected):
                        continue
                    fields = history_lookup.match_fields(expected)
                    if sealed:
                        add(sealed_matches.load_slot(
                            text, fields, None, lambda part, _: history_lookup.decode_event(part, _event_model)))
                        if len(accepted) == len(expected):
                            break
                        continue
                    text = history_lookup.without_other_matches(text, fields)
                add(history_lookup.decode_event(text, _event_model))

    if set(expected) != set(accepted):
        raise G2IntegrityError("Confirmed Edition has no verified played slot")
    return accepted


def viewer_edition_scores(opened, *, edition_id, revision_id=None, offset=0, limit=_MAX_SCORES):
    def project(probe):
        _, publication = viewer_publication(probe, edition_id)
        started = publication is not None and publication["draw_outcome"] == "drawn"
        authority = probe.history_edition(edition_id) if started else None
        confirmed = authority is not None and authority.result_confirmed
        # Both checks matter: an internal Edition is not public merely because
        # it has evidence, and a public draw is not a completed result.
        matches = _played(probe, edition_id)["matches"] if confirmed else []
        part, page = _page(len(matches), offset, limit)
        displayed = matches[part]
        indexed = {match["match_id"]: match for match in displayed}
        if len(indexed) != len(displayed):
            raise G2IntegrityError("Duplicate Saved Viewer match identity")
        slots = _actual_slots(probe, edition_id, indexed) if indexed else {}
        names = _names(probe) if indexed else {}
        rows = [{**slots[mid], "player_a_name": names.get(slots[mid]["player_a_id"]),
                 "player_b_name": names.get(slots[mid]["player_b_id"])} for mid in indexed]
        return {
            "schema_version": "gen2_managed_viewer_edition_scores.v1",
            "run_id": probe.run_id,
            "viewer_branch_id": probe.pointer_id,
            "revision_id": probe.head_id,
            "edition_id": edition_id,
            "confirmed": confirmed,
            **page,
            "rows": rows,
        }

    return _saved_view(opened, revision_id, project)
