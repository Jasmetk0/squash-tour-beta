"""One stock four-Edition W3 publication, with no W3 sporting authority."""

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.calendar_global_slots import next_schedule
from beta_engine.domain.tournaments.calendar_tour import published_edition_results
from beta_engine.experiment_gen2.fax_four_w2_completion import (
    FINAL_SEQUENCE as SOURCE_SEQUENCE,
)
from beta_engine.experiment_gen2.fax_four_w2_completion import (
    W2_SLOT_NUMBERS,
    FrozenFourW2,
    _authority_text,
    _editions,
    _future_text,
    _played,
    _playing_text,
    require_complete_four_w2,
)
from beta_engine.experiment_gen2.fax_four_w2_draw import (
    FOUR_W2_DRAW_ID,
    FOUR_W2_PLAY_ID,
)
from beta_engine.experiment_gen2.fax_four_w2_publication import _require_command
from beta_engine.experiment_gen2.fax_w2_publication import _PREFIXES
from beta_engine.experiment_gen2.l5store import ClosedSeq, digest_text
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from beta_engine.experiment_gen2.runtime_l5 import acc_fold

PUBLICATION_SEQUENCE = SOURCE_SEQUENCE + 1


def _terminal_source(rt, *, frozen):
    # The post-reducer runtime has new closed roots. Only verify the real
    # Signed predecessor here; separately compare its physical manifest below.
    current, future = _editions(rt.signed)
    if (
        type(frozen) is not FrozenFourW2
        or (frozen.run_id, frozen.branch_id) != (rt.run_id, rt.branch_id)
        or frozen.source_head not in rt._fax_review_heads
        or frozen.publication_head != rt._w2_publication
        or _played(rt.signed, rt.saved) != len(W2_SLOT_NUMBERS)
        or _playing_text(current, rt.signed.week) != frozen.playing_text
        or _future_text(future, rt.signed.week, frozen.publication_head)
        != frozen.future_text
        or _authority_text(rt.signed) != frozen.authority_text
        or not current.result_confirmed
        or not current.tournament_fingerprint
        or next_schedule(rt.signed, rt.saved) != (None, (), None)
        or len(rt.saved.tournaments) != 1
        or rt.saved.tournaments[0].tournament_id != FOUR_W2_PLAY_ID
    ):
        raise G2IntegrityError(
            "Four-Edition W3 publication requires the exact complete WT003 result"
        )
    return current, rt.saved.tournaments[0]


def require_four_w3_publication_command(rt, command, *, frozen):
    """Fence the stock Preview/Execute at independently replayed clean seq32."""
    if rt.header["sequence"] != SOURCE_SEQUENCE:
        raise G2Unsupported(
            "Four-Edition W3 publication requires exact Saved sequence 32"
        )
    _require_command(rt, command)
    require_complete_four_w2(rt, frozen=frozen)
    _terminal_source(rt, frozen=frozen)


def _require_w3_position(rt, *, frozen):
    state = rt.state
    if (
        type(frozen) is not FrozenFourW2
        or (frozen.run_id, frozen.branch_id) != (rt.run_id, rt.branch_id)
        or frozen.source_head not in rt._fax_review_heads
        or frozen.publication_head != rt._w2_publication
        or (state.week.season_index, state.week.week, state.week.ordinal) != (0, 3, 2)
        or state.week != rt.cp.week
        or state.slot_cursor
        or len(state.editions) != 1
        or rt.cp.tournaments
        or len(rt.cp.events) != 1
        or not isinstance(rt.cp.events[0], CalendarNativeSportingWeek)
    ):
        raise G2IntegrityError(
            "Four-Edition W3 publication must leave only unplayed WT004"
        )
    (future,) = state.editions
    if (
        future.edition.edition_id != FOUR_W2_DRAW_ID
        or future.edition.week != state.week
        or _future_text(future, state.week, frozen.publication_head)
        != frozen.future_text
    ):
        raise G2IntegrityError("Four-Edition W3 publication changed the original WT004")
    number, due, opened = next_schedule(state, rt.cp)
    if (
        number != 1
        or opened is not None
        or not due
        or any(a is not future or not players for a, _, players in due)
    ):
        raise G2IntegrityError(
            "Four-Edition W3 publication does not offer only stock WT004"
        )


def _preserved_history(rt, *, frozen, saved_summary, authority, appended_result):
    """Read two ordered digest directories per sequence; never inflate bodies."""
    prior_closed = saved_summary["closed"]
    if set(prior_closed) != set(rt.closed):
        raise G2IntegrityError(
            "Four-Edition publication changed physical sequence names"
        )
    old = {name: ClosedSeq(name, **part) for name, part in prior_closed.items()}
    roots = tuple(sorted((name, seq.root) for name, seq in old.items()))
    if roots != frozen.physical_prefix[0]:
        raise G2IntegrityError(
            "Four-Edition publication changed the frozen W1 closed history"
        )
    for component, names in _PREFIXES.items():
        sequences = rt.store.get_json(rt.header["components"][component])["seqs"]
        for name in names:
            part = sequences[name]
            previous = old[name].element_digests(rt.store)
            window, closed = rt.windows[name], rt.closed[name]
            after = closed.element_digests(rt.sink)
            before_all = [*previous, *part["window"]]
            after_all = [*after, *window.digests]
            if (
                old[name].base != part["base"]
                or old[name].root != part["closed_root"]
                or acc_fold(GENESIS, previous) != part["closed_acc"]
                or acc_fold(part["closed_acc"], part["window"]) != part["acc"]
                or len(before_all) != part["count"]
                or acc_fold(GENESIS, after) != window.acc
                or len(after_all) != len(before_all) + (name != "tour.editions")
                or after_all[: len(before_all)] != before_all
            ):
                raise G2IntegrityError(
                    f"Four-Edition W3 publication changed the {name} prefix"
                )
    entries = {
        "tour.results": [appended_result],
        "tour.submissions": [
            digest_text(u_text(s.model_dump(mode="json")))
            for s in authority.submissions
        ],
    }
    for name in old.keys() - {name for names in _PREFIXES.values() for name in names}:
        if rt.closed[name].element_digests(rt.sink) != [
            *old[name].element_digests(rt.store),
            *entries.get(name, ()),
        ]:
            raise G2IntegrityError(
                f"Four-Edition W3 publication changed the {name} directory"
            )
    if not set(entries) <= set(old):
        raise G2IntegrityError(
            "Four-Edition W3 publication is missing its ranking directories"
        )


def require_four_w3_publication_successor(rt, *, frozen):
    """Verify stock closure, predecessor evidence and new W3 publication."""
    if rt.header["sequence"] != SOURCE_SEQUENCE or len(rt.pending) != 1:
        raise G2Unsupported(
            "Four-Edition W3 publication requires one executed Week Transition"
        )
    ((request, _),) = rt.pending
    command = CalendarTourCommand.model_validate(request["command"])
    _require_command(rt, command)
    authority, tournament = _terminal_source(rt, frozen=frozen)
    _require_w3_position(rt, frozen=frozen)
    source, target = rt.signed.week, rt.state.week
    if (
        target.calendar != source.calendar
        or "k27" not in rt.summary
        or len(rt.state.transitions) != 1
        or len(rt.state.rankings) != 2
        or rt.state.rankings[0] != rt.signed.rankings[-1]
        or len(rt.state.receipts) != 1
    ):
        raise G2IntegrityError(
            "Four-Edition W3 publication must append one exact W3 ranking and command"
        )
    (transition,) = rt.state.transitions
    rank = rt.state.rankings[-1]
    (receipt,) = rt.state.receipts
    (advance,) = rt.cp.events
    event = transition.public_event
    life = rt.lifecycle.get(target.ordinal)
    owner = rt.run_id, rt.branch_id
    if (
        receipt.command_id != command.command_id
        or receipt.request["command"] != command.model_dump(mode="json")
        or transition.completed_week != source
        or transition.target_week != target
        or transition.command_id != command.command_id
        or advance.advance.completed_week != source
        or advance.advance.target_week != target
        or transition.sporting_advance_fingerprint != advance.advance.fingerprint
        or life is None
        or life.week != target
        or (life.run_id, life.branch_id) != owner
        or advance.lifecycle_fingerprint != life.fingerprint
        or rt.state.lifecycle_fingerprint != life.fingerprint
        or rt.health.week != target
        or (rt.health.run_id, rt.health.branch_id) != owner
        or getattr(rt.health, "source_lifecycle_fingerprint", None) != life.fingerprint
        or advance.health_fingerprint != rt.health.fingerprint
        or transition.health_fingerprint != rt.health.fingerprint
        or (rank.run_id, rank.branch_id) != owner
        or (rank.week.season_index, rank.week.week) != (0, 3)
        or transition.ranking_fingerprint != rank.fingerprint
        or event.get("kind") != "week_transition_completed"
        or event.get("source_command_id") != command.command_id
        or event.get("ranking_fingerprint") != rank.fingerprint
        or event.get("week") != target.model_dump(mode="json")
        or event.get("announced_edition_ids") != []
    ):
        raise G2IntegrityError(
            "Four-Edition publication has foreign W3 transition evidence"
        )
    previous = rt.store.get_json(rt.header["summary"])
    old_rows = previous["ranking_results"]
    models = tuple(published_edition_results(authority, tournament, rt.clock))
    results = [r.model_dump(mode="json") for r in models]
    meta = rt.clock.to_metadata()
    appended_row = {
        "edition_id": FOUR_W2_PLAY_ID,
        "week": source.ordinal,
        "calendar": meta,
        "results": results,
        "digest": digest_text(u_text(results)),
        "expires": max((rt._expiry(r) for r in models), default=0),
    }
    if (
        u_text(old_rows) != frozen.contributions_text
        or not results
        or appended_row["expires"] <= target.ordinal
        or rt.summary["ranking_results"] != [*old_rows, appended_row]
    ):
        raise G2IntegrityError(
            "Four-Edition W3 publication changed W1 or stock WT003 contributions"
        )
    blob = digest_text(
        u_text({"edition_id": FOUR_W2_PLAY_ID, "calendar": meta, "results": results})
    )
    _preserved_history(
        rt,
        frozen=frozen,
        saved_summary=previous,
        authority=authority,
        appended_result=blob,
    )


def require_published_four_w3(rt, *, frozen):
    """Recognize clean seq33 after replay has checked the actual successor."""
    if (
        rt.header["sequence"] != PUBLICATION_SEQUENCE
        or rt.pending
        or rt.state != rt.signed
        or rt.cp != rt.saved
    ):
        raise G2Unsupported(
            "Four-Edition W3 has not reached its exact final Saved position"
        )
    _require_w3_position(rt, frozen=frozen)
