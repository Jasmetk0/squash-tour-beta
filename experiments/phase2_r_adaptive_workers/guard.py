"""Additional checks for R's private worker pipe at ecdf78ffa.

Only the engine's own spawned processes are trusted to send pickles. These
checks do not make decoding data from arbitrary senders safe.
"""

import os
import pickle

from beta_engine.experiment_gen2 import match_workers as mw
from beta_engine.experiment_gen2.ledger import G2IntegrityError

_KEYS = (
    "G2_CPP_CANONICAL",
    mw.RNG_FLAG,
    "SQUASH_GEN2_CPP_CANONICAL",
    "SQUASH_GEN2_NATIVE",
)
_PICKLE_HEADER = bytes((0x80, pickle.HIGHEST_PROTOCOL))


def settings():
    """Track writer and RNG as in stock, plus math and extension availability."""
    return tuple(os.environ.get(key) for key in _KEYS)


def strict_reply(reply, codec):
    """Reject malformed envelopes before calling the stock private decoder."""
    if type(reply) is not bytes or len(reply) <= 33:
        raise G2IntegrityError("Incomplete match worker reply")
    tag = reply[32:33]
    if tag == mw._GRAPH and codec is not None:
        return reply
    if (
        tag == mw._PICKLE
        and reply.startswith(_PICKLE_HEADER, 33)
        and reply.endswith(pickle.STOP)
    ):
        return reply
    raise G2IntegrityError("Invalid match worker encoding")


def _same_task(context, anchor, result):
    rally, timeline, stamina = result.rally_log, result.timeline_log, result.stamina_log
    return (
        all(
            log is not None and log.match_id == context.match_id
            for log in (result, rally, timeline, stamina)
        )
        and result.player_a_id == context.player_a.player.player_id
        and result.player_b_id == context.player_b.player.player_id
        and (result.best_of, result.games_to, result.win_by)
        == (context.best_of, context.games_to, context.win_by)
        and rally.input_snapshot_hash == timeline.input_snapshot_hash == anchor
        and len(rally.events) == rally.total_rallies == timeline.rally_event_count
        and len(timeline.events) == timeline.total_timeline_events
        and len(stamina.transitions) == stamina.total_transitions
        and stamina.timeline_log_hash == timeline.match_log_hash
    )


def check_result(task, reply, result, *, verified=False):
    """Run after stock _result and before publishing the fingerprint.

    Only stock verify mode independently replays the task, including its seed.
    In fast mode validate identity and recompute the canonical digest locally.
    """
    if type(result) is not mw.MatchResult or not _same_task(task[0], task[2], result):
        raise G2IntegrityError("Match worker task or logs differ")
    if not verified:
        token = mw.played_fingerprints.set(None)
        try:
            if mw._result_fingerprint(result, None) != reply[:32].hex():
                raise G2IntegrityError("Match worker fingerprint differs")
        finally:
            mw.played_fingerprints.reset(token)
    return result
