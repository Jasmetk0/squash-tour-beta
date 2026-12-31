"""Internal L5 Lifecycle and Health closing policy.

The first transition still runs the complete production verifiers. Save closes
the verified prefix, leaving exactly the current pair in the window. Subsequent
transitions verify the new edge and reproduce the ORIGINAL proofs. The ordered
lifecycle digest list is still O(weeks), but no closed player models are needed.
As with K-24, the summary is authenticated relative to HEAD. Only replay from
the trusted migration base proves that the stored facts were derived correctly.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import struct
from collections import OrderedDict
from typing import NamedTuple
from unittest.mock import patch

from beta_engine.domain.replay_scope import identity_value, replay_value_scope
from beta_engine.experiment_gen2.l5hash import (
    CTX_BYTES,
    STATE_KIND,
    Sha256State,
    canonical_bytes,
)
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError, sha, u_text

POLICY = "g2.l5.closing.k27.v1"
LIFE, HEALTH = "lifecycle.states", "health.states"


def _health_prefix(data, count):
    """Check K-24 ABI invariants before passing a persisted context to OpenSSL."""
    if data.get("kind") != STATE_KIND or data.get("closed") != count:
        raise G2IntegrityError("K-27 foreign or incomplete Health prefix")
    try:
        raw = base64.b64decode(data["state"], validate=True)
    except (ValueError, KeyError, TypeError) as exc:
        raise G2IntegrityError("K-27 invalid Health SHA-256 encoding") from exc
    if len(raw) != CTX_BYTES:
        raise G2IntegrityError("K-27 invalid Health SHA-256 context size")
    low_bits = struct.unpack_from("=I", raw, 32)[0]
    buffered, length = struct.unpack_from("=II", raw, 104)
    if length != 32 or buffered >= 64 or low_bits % 512 != buffered * 8:
        raise G2IntegrityError("K-27 invalid Health SHA-256 context")
    return Sha256State(raw)


def _extend(state, count, values):
    for value in values:
        if count:
            state.update(b",")
        state.update(canonical_bytes(value))
        count += 1
    return state


def _source(rt):
    # Same empty snapshot as CalendarTourService._transition_candidate for v13.
    from beta_engine.domain.saved_run_prospect_source import (
        RunProspectSourceSnapshot,
    )

    return rt.source or RunProspectSourceSnapshot("run_prospect_source.v1", rt.run_id, (), sha("[]"))


def mirror_prospects(rt):
    """Project only the signed rows into the private in-memory L5 mirror.

    L5 does not have a live production Run database. Keep the unmodified
    application check and require byte-for-value round-trip of this projection.
    """
    from beta_engine.infrastructure.db.models import RunProspectModel
    from beta_engine.infrastructure.db.run_prospect_source_state import (
        validate_live_run_prospect_source_against_saved,
    )

    session = rt.mirror.session
    for row in rt.source.records:
        fields = dict(row)
        for key in ("profile", "development", "potential", "traits"):
            fields["trait_json" if key == "traits" else key + "_json"] = u_text(fields.pop(key))
        session.add(RunProspectModel(run_id=rt.run_id, **fields))
    session.flush()
    if validate_live_run_prospect_source_against_saved(session, rt.payload, run_id=rt.run_id) != rt.source:
        raise G2IntegrityError("K-27 prospect projection differs from its Saved source")
    session.commit()


def _submissions(rt):
    return rt.all_submissions(tuple(s for a in rt.state.editions for s in a.submissions))


def _births(lifecycle):
    return {
        str(s.week.ordinal): [s.birth_event.fingerprint,
                              {p.player_id: p.country_code for p in s.birth_event.births}]
        for s in lifecycle if getattr(s, "birth_event", None) is not None
    }


def _countries(births):
    return {pid: country for _, players in births.values() for pid, country in players.items()}


def _directory_record(text):
    try:
        record = json.loads(text)
    except json.JSONDecodeError as exc:
        raise G2IntegrityError("Invalid K-27 directory JSON") from exc
    if not isinstance(record, dict):
        raise G2IntegrityError("Invalid K-27 directory record")
    return record


def _directory_records(reader, keys):
    """Authenticate in bounded groups, then restore the committed order."""
    if not all(isinstance(key, str) for key in keys):
        raise G2IntegrityError("K-27 directory contains an invalid digest")
    for start in range(0, len(keys), 500):
        batch = keys[start:start + 500]
        records = reader.get_blobs(batch)
        for key in batch:
            yield _directory_record(records[key])


def _segment_keys(seq, reader):
    """Authenticate each frozen page once and append the current tail."""
    keys = []
    for page in _directory_records(reader, seq.pages):
        if page.get("kind") != "g2.l5.page.v1" or page.get("seq") != seq.name:
            raise G2IntegrityError(f"K-27 {seq.name} has a foreign page")
        if not isinstance(page.get("segments"), list) or not page["segments"]:
            raise G2IntegrityError("Empty or invalid K-27 page")
        keys.extend(page["segments"])
    keys.extend(seq.tail)
    return keys


def _directory_digests(seq, reader):
    """Verify each segment anew on every command, including after a prior good read."""
    digests = []
    for segment in _directory_records(reader, _segment_keys(seq, reader)):
        seq._check_segment(segment)
        if type(segment.get("start")) is not int or segment["start"] != len(digests):
            raise G2IntegrityError("Closed segments are not contiguous")
        elements = segment.get("elements")
        if not isinstance(elements, list) or not elements:
            raise G2IntegrityError("Empty or invalid K-27 segment")
        digests.extend(elements)
    if len(digests) != seq.base:
        raise G2IntegrityError("Closed segments do not add up to their base")
    return digests


def _ids(rt, name, *, persisted=False):
    """Read authenticated segment directories only. Never fetch the old rosters."""
    from beta_engine.experiment_gen2.runtime_l5 import acc_fold

    seq = rt.closed[name]
    reader = rt.store if persisted else rt.sink
    digests = _directory_digests(seq, reader)
    if acc_fold(GENESIS, digests) != rt.windows[name].acc:
        raise G2IntegrityError(f"K-27 {name} directory differs from its accumulator")
    return digests


def _check_pair(rt, ordinal, life, health, prior_life, prior_health):
    from beta_engine.domain.players.calendar_native_health_transition import (
        CalendarNativeHealthTransitionState,
    )

    for state, previous in ((life, prior_life), (health, prior_health)):
        if (state.week.ordinal != ordinal or state.predecessor_fingerprint != previous
                or (state.run_id, state.branch_id) != (rt.run_id, rt.branch_id)
                or state.source_initial_world_fingerprint != rt.payload["content"]["initial_world"]["fingerprint"]):
            raise G2IntegrityError(f"K-27 invalid owner or predecessor at week {ordinal}")
    if (isinstance(health, CalendarNativeHealthTransitionState)
            and health.source_lifecycle_fingerprint != life.fingerprint):
        raise G2IntegrityError(f"K-27 Health bound to another lifecycle at week {ordinal}")
    if tuple(p.player_id for p in life.players) != tuple(p.player_id for p in health.players):
        raise G2IntegrityError(f"K-27 roster mismatch at week {ordinal}")


def check_head(rt):
    """Validate the live boundary, including the production hash of all Health states."""
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
        CalendarNativeSportingWeek,
    )

    facts = rt.summary["k27"]
    ordinal = rt.cp.week.ordinal
    if (ordinal < 1 or any(rt.closed[k].base != ordinal or len(rt.windows[k].objs) != 1
                           for k in (LIFE, HEALTH))):
        raise G2IntegrityError("K-27 needs a single current pair and a complete prefix")
    life, health = rt.windows[LIFE].objs[0], rt.windows[HEALTH].objs[0]
    _check_pair(rt, ordinal, life, health, _ids(rt, LIFE)[-1], _ids(rt, HEALTH)[-1])
    event = next((e for e in reversed(rt.cp.events) if isinstance(e, CalendarNativeSportingWeek)), None)
    state = _health_prefix(facts["health"], ordinal)
    history = _extend(state, ordinal, [health.model_dump(mode="json")]).update(b"]").hexdigest()
    if (event is None or event.advance.target_week != rt.cp.week or life.week != rt.cp.week
            or health.week != rt.cp.week or facts["source"] != _source(rt).fingerprint
            or event.lifecycle_fingerprint != life.fingerprint or rt.state.lifecycle_fingerprint != life.fingerprint
            or event.health_fingerprint != health.fingerprint or event.health_history_fingerprint != history):
        raise G2IntegrityError("K-27 history differs from the native checkpoint or source")


def close_history(rt, record):
    """Stage old pairs in the same sink and transaction as their Tour and checkpoint."""
    life = rt._saved_life + tuple(rt._draft_life)
    health = rt._saved_health + tuple(rt._draft_health)
    offset = rt.closed[LIFE].base
    stop = rt.cp.week.ordinal
    if not (rt.closed[HEALTH].base == offset < stop and len(life) == len(health) == stop + 1 - offset
            and all(a.week.ordinal == b.week.ordinal == i
                    for i, (a, b) in enumerate(zip(life, health, strict=True), offset))):
        raise G2IntegrityError("K-27 cannot close a gap or a misaligned pair")
    previous = rt.summary.get("k27")
    if previous is None:
        if offset:
            raise G2IntegrityError("K-27 cannot bootstrap from a partial L5 history")
        prefix = Sha256State().update(b"[")
        first_week = life[0].week.model_dump(mode="json")
        births = _births(life)
    else:
        prefix = _health_prefix(previous["health"], offset)
        first_week = previous["first_week"]
        births = {**previous["births"], **_births(life[1:])}
    _extend(prefix, offset, (h.model_dump(mode="json") for h in health[:-1]))
    rt.summary["k27"] = {
        "health": {"kind": STATE_KIND, "closed": stop, "state": base64.b64encode(prefix.raw()).decode()},
        "source": _source(rt).fingerprint,
        "first_week": first_week,
        "births": births,
        # Keep the order too: it matters when two first applications tie.
        "submissions": sha(u_text([s.fingerprint for s in _submissions(rt)])),
    }
    for name, states in ((LIFE, life), (HEALTH, health)):
        rt._close(name, states[:-1], [])
        record[name] = len(states) - 1
    rt._saved_life, rt._saved_health = (), ()
    rt._draft_life, rt._draft_health = [life[-1]], [health[-1]]
    rt.lifecycle = {stop: life[-1]}
    check_head(rt)


def _state_bytes(rt, state):
    """Canonical bytes of the validated state itself, never the stored text."""
    encoded = rt._native_writer.model(state) if rt._native_writer is not None else None
    return encoded if encoded is not None else canonical_bytes(state.model_dump(mode="json"))


def _know_fingerprint(state, digest):
    """Use a digest just proved for this frozen object, inside a replay scope only."""
    identity_value(state, "fingerprint", lambda: digest)


def _read_pair(rt, reader, ordinal, life, health):
    return _read_states(rt, reader, ordinal, life, health)[0]


def _read_states(rt, reader, ordinal, life, health):
    """The strict pair and the canonical bytes of both states."""
    from beta_engine.domain.players.health import PlayerHealthWeekState
    from beta_engine.domain.players.lifecycle import PlayerLifecycleWeekState
    from beta_engine.domain.players.saved_week_state import (
        _parse_health_json, _parse_lifecycle_json,
    )

    if min(len(life), len(health)) <= ordinal:
        raise G2IntegrityError("K-27 incomplete week")
    pair, bodies = [], []
    for digests, parse in ((life, _parse_lifecycle_json), (health, _parse_health_json)):
        text = reader.get_blob(digests[ordinal])
        value = parse(text)
        body = _state_bytes(rt, value)
        # The old weekly schemas define their own fingerprint encoding.
        if (hashlib.sha256(body).hexdigest() != digests[ordinal]
                or isinstance(value, (PlayerHealthWeekState, PlayerLifecycleWeekState))
                and value.fingerprint != digests[ordinal]):
            raise G2IntegrityError("K-27 state differs from its canonical bytes")
        _know_fingerprint(value, digests[ordinal])
        pair.append(value)
        bodies.append(body)
    _check_pair(rt, ordinal, *pair, life[ordinal-1] if ordinal else None, health[ordinal-1] if ordinal else None)
    return tuple(pair), bodies


def history_at(rt, ordinal):
    """Strictly decode one pair from this pointer's authenticated history, without caching it."""
    if type(ordinal) is not int or not 0 <= ordinal <= rt.cp.week.ordinal:
        raise ValueError("Week is outside this Branch history")
    ids = [_ids(rt, name) + rt.windows[name].digests for name in (LIFE, HEALTH)]
    return _read_pair(rt, rt.sink, ordinal, *ids)


class _Audited(NamedTuple):
    """What one complete audit of this process found, week by week."""

    pairs: tuple  # the digests of both states of each week
    before: tuple  # the Health prefix before each week, see ``Sha256State.raw``
    births: tuple  # of each week
    first_week: dict


_LOG = logging.getLogger(__name__)
_AUDITED = OrderedDict()  # (run, sporting Branch, initial world) -> the newest audit
_AUDITED_LIMIT = 4


def _remembers(rt):
    from beta_engine.experiment_gen2 import verified_heads

    return verified_heads.only_in_process() and not rt._replay


def _after_week(rt, before, pairs, ordinal):
    """The Health prefix after this week, from its authenticated bytes and the prefix before it.

    A checked state has exactly the bytes of its digest, so the stored text is its body.
    """
    prefix = Sha256State(before)
    if ordinal:
        prefix.update(b",")
    return prefix.update(rt.store.get_blob(pairs[ordinal][1]).encode("utf-8")).raw()


def _audited_weeks(rt, key, pairs):
    """The remembered audit and how many of its first weeks stand for the same states here.

    Only within one process and only where head proofs of a process are allowed,
    see verified_heads.py. A week was checked against nothing but the states up to
    it and the key. Its stored bodies are read and authenticated again.
    """
    from beta_engine.experiment_gen2 import verified_heads

    known = _AUDITED.get(key)
    if known is None or not _remembers(rt):
        return None, 0
    count = 0
    for old, new in zip(known.pairs, pairs, strict=False):
        if old != new:
            break
        count += 1
    try:
        verified_heads.prove_stored(rt.store, [digest for pair in pairs[:count] for digest in pair])
    except Exception as failure:
        # The complete audit reports what is wrong, exactly as without this.
        _LOG.warning("Known weeks are audited again: %s", failure)
        return None, 0
    return known, count


def stored_pairs(rt):
    """The key of a remembered audit and the digests of both states of each stored week, the current one included."""
    ids = [_ids(rt, name, persisted=True) + rt.windows[name].digests for name in (LIFE, HEALTH)]
    return (rt.run_id, rt.branch_id, rt.payload["content"]["initial_world"]["fingerprint"]), tuple(zip(*ids, strict=True))


def known_weeks(key, pairs):
    """With how many weeks of the remembered audit these begin. Says nothing about their stored bodies."""
    known = _AUDITED.get(key)
    if known is None:
        return 0
    return next((i for i, (old, new) in enumerate(zip(known.pairs, pairs)) if old != new),
                min(len(known.pairs), len(pairs)))


def _check_carry(ordinal, previous, life, health):
    from beta_engine.domain.players.calendar_native_health_transition import (
        CalendarNativeHealthTransitionState,
        advance_native_health_week,
    )

    if isinstance(health, CalendarNativeHealthTransitionState) and (
        previous is None or health != advance_native_health_week(
            previous_lifecycle=previous[0], previous_health=previous[1], next_lifecycle=life,
        )
    ):
        raise G2IntegrityError(f"K-27 natural Health replay failed at week {ordinal}")


def check_weeks(rt, reader, ids, first, stop, opening):
    """Check weeks ``first`` to ``stop - 1`` like ``audit_history`` and return the births of each.

    The week before them is read as well, because ``first`` continues from it.
    """
    previous, births = None, []
    for i in range(max(first - 1, 0), stop):
        with replay_value_scope(fresh=True):
            if previous is not None:
                for state, digests in zip(previous, ids, strict=True):
                    _know_fingerprint(state, digests[i - 1])
            life, health = _read_pair(rt, reader, i, *ids)
            if i == 0 and life.week.model_dump(mode="json") != opening:
                raise G2IntegrityError("K-27 opening week differs from history")
            if i >= first:
                _check_carry(i, previous, life, health)
                births.append(_births((life,)))
            previous = life, health
    return tuple(births)


def audit_history(rt):
    """Stream *stored* bodies, not replay's pending replacements for missing data.

    Check the prefix state, each link, natural Health carry, birth facts and
    old applications. K-20 separately re-executes all commands from migration.
    """
    from beta_engine.experiment_gen2.history_readers import checked_births

    facts = rt.summary["k27"]
    check_head(rt)
    key, pairs = stored_pairs(rt)
    ids = [[pair[side] for pair in pairs] for side in (0, 1)]
    stop = rt.cp.week.ordinal
    known, count = _audited_weeks(rt, key, pairs[:stop + 1])
    before = list(known.before[:count]) if count else []
    born = list(known.births[:count]) if count else []
    first_week = known.first_week if count else None
    if count and first_week != facts["first_week"]:
        raise G2IntegrityError("K-27 opening week differs from history")
    if _remembers(rt):
        for week_births in checked_births(rt, key, pairs, count, stop, facts["first_week"]):
            before.append(_after_week(rt, before[-1], pairs, count - 1) if count
                          else Sha256State().update(b"[").raw())
            # Both bodies are read again at their turn: they may have changed since the check.
            rt.store.get_blob(pairs[count][0])
            born.append(week_births)
            first_week = facts["first_week"]
            count += 1
    # The last known week is read again: the next one continues from its states.
    start = max(count - 1, 0)
    prefix = Sha256State(before[start]) if count else Sha256State().update(b"[")
    del before[start:], born[start:]
    births = {player: fact for week in born for player, fact in week.items()}
    previous = None
    for i in range(start, stop + 1):
        # _read_states and natural carry ask for the same freshly parsed
        # fingerprints several times. Expire this memo every week and keep
        # only what last week's own bytes proved about the carried pair.
        with replay_value_scope(fresh=True):
            if previous is not None:
                for state, digests in zip(previous, ids, strict=True):
                    _know_fingerprint(state, digests[i - 1])
            (life, health), (_, health_body) = _read_states(rt, rt.store, i, *ids)
            if i == 0:
                first_week = life.week.model_dump(mode="json")
                if first_week != facts["first_week"]:
                    raise G2IntegrityError("K-27 opening week differs from history")
            if i >= count:
                _check_carry(i, previous, life, health)
            before.append(prefix.raw())
            if i < stop:
                if i:
                    prefix.update(b",")
                prefix.update(health_body)
            born.append(_births((life,)))
            births.update(born[-1])
            previous = life, health
    if prefix.raw() != _health_prefix(facts["health"], stop).raw() or births != facts["births"]:
        raise G2IntegrityError("K-27 summary differs from closed history")
    _applications(_submissions(rt), life, facts)
    if _remembers(rt):
        _AUDITED[key] = _Audited(pairs[:stop + 1], tuple(before), tuple(born), first_week)
        _AUDITED.move_to_end(key)
        while len(_AUDITED) > _AUDITED_LIMIT:
            _AUDITED.popitem(last=False)
    return {"weeks": stop + 1, "birth_events": len(births)}


def _applications(submissions, previous, facts):
    """Bind all already checked applications and check new Entry eligibility at its own week."""
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from beta_engine.domain.players.calendar_native_birth_replay import (
        _compatible_calendar,
    )

    first = RunWeekPosition.model_validate_json(u_text(facts["first_week"]))
    roster = {p.player_id: p for p in previous.players}
    ids, by_player, old, fingerprints = set(), {}, [], []
    for sub in submissions:
        if (sub.schema_version != "tournament_application_submission_authority.v2"
                or (sub.run_id, sub.branch_id) != (previous.run_id, previous.branch_id)
                or not isinstance(sub.submission_week, RunWeekPosition)
                or not _compatible_calendar(first, sub.submission_week) or sub.application_id in ids):
            raise G2IntegrityError("K-27 invalid or duplicate application")
        ids.add(sub.application_id)
        fingerprints.append(sub.fingerprint)
        ordinal = sub.submission_week.ordinal
        if ordinal < previous.week.ordinal:
            old.append(fingerprints[-1])
        elif ordinal == previous.week.ordinal:
            player = roster.get(sub.player_id)
            if player is None or player.status != "active" or player.age < 15:
                raise G2IntegrityError("K-27 Entry before birth or after retirement")
        else:
            raise G2IntegrityError("K-27 future application")
        earlier = by_player.get(sub.player_id)
        if earlier is None or sub.decision_position < earlier.decision_position:
            by_player[sub.player_id] = sub
    if sha(u_text(old)) != facts["submissions"]:
        raise G2IntegrityError("K-27 historical applications changed")
    if len({s.nr_tie_break_token for s in by_player.values()}) != len(by_player):
        raise G2IntegrityError("K-27 duplicate first Entry token")
    return tuple(sorted(fingerprints))


def _birth_proof(rt, *, states, source, world_package_id, submissions):
    """Verify one new edge using the same domain primitives as native birth replay."""
    from beta_engine.domain.players import calendar_native_birth_replay as replay

    facts = rt.summary["k27"]
    if (len(states) != 2 or states[0] is not rt._saved_life[0]
            or source.run_id != rt.run_id or source.fingerprint != facts["source"]
            or world_package_id != rt.world.world_package_id):
        raise G2IntegrityError("K-27 foreign birth replay inputs")
    previous, current = states
    if (not isinstance(current, replay.CalendarTourLifecycleState)
            or current.week.ordinal != previous.week.ordinal + 1
            or not replay._compatible_calendar(previous.week, current.week)):
        raise G2IntegrityError("K-27 discontinuous lifecycle")
    fingerprints = _applications(submissions, previous, facts)
    effective = source.for_week(current.week.ordinal)
    event = replay.build_calendar_prospect_birth_event(
        predecessor=previous, target=current.week, source=effective, world_package_id=world_package_id,
    )
    decisions = replay._signed_turn_pro_entries(previous, current)
    if isinstance(current, replay.CalendarTourLifecycleIntakeState):
        if current.birth_event != event:
            raise G2IntegrityError("K-27 birth differs from Signed source")
        expected = replay.advance_calendar_lifecycle_with_prospects(previous, event, submissions, decisions)
    else:
        if event.births:
            raise G2IntegrityError("K-27 missing birth")
        expected = replay.advance_calendar_lifecycle(previous, current.week, submissions, decisions)
    if current != expected or current.predecessor_fingerprint != previous.fingerprint:
        raise G2IntegrityError("K-27 lifecycle differs from replay")
    births = {**facts["births"], **_births((current,))}
    return replay.CalendarNativeBirthReplayProof(
        run_id=rt.run_id, branch_id=rt.branch_id,
        source_run_prospect_fingerprint=effective.fingerprint, source_world_package_id=world_package_id,
        source_initial_world_fingerprint=current.source_initial_world_fingerprint, last_week=current.week,
        lifecycle_fingerprints=(*_ids(rt, LIFE), previous.fingerprint, current.fingerprint),
        birth_event_fingerprints=tuple(births[str(i)][0] if str(i) in births else None
                                       for i in range(1, current.week.ordinal + 1)),
        submission_fingerprints=fingerprints, admitted_player_ids=tuple(sorted(_countries(births))),
    )


def install(rt, stack, week, bridge):
    """Adapt only the scoped native transition, preserving hashes, counts and new rows."""
    from beta_engine.domain.players.calendar_native_health_transition import (
        advance_native_health_week,
    )

    native_week, canonical, turn_pro = week.prepare_native_tour_week, week.canonical_hash, week._native_turn_pro
    facts = rt.summary["k27"]
    count = rt.closed[HEALTH].base

    def prepare(*, saved_health, signed_lifecycle, next_lifecycle):
        if (len(saved_health) != 1 or len(signed_lifecycle) != 1 or saved_health[0] is not rt.health
                or signed_lifecycle[0] is not rt.lifecycle[rt.cp.week.ordinal]):
            raise G2IntegrityError("K-27 requires the exact current Signed pair")
        new = advance_native_health_week(previous_health=rt.health, previous_lifecycle=signed_lifecycle[0],
                                         next_lifecycle=next_lifecycle)
        return rt.health, new

    def history_hash(value):
        if not isinstance(value, list):
            return canonical(value)
        if len(value) != 2 or value[0].get("schema_version") != rt.health.schema_version:
            raise G2IntegrityError("K-27 unexpected Health list encoding")
        return _extend(_health_prefix(facts["health"], count), count, value).update(b"]").hexdigest()

    def transition(**kwargs):
        impact, successor = native_week(**kwargs)
        # Production slices by len(health) first. Only the new row is emitted.
        impact["source_health_state_count"] += count
        return impact, successor

    def with_countries(**kwargs):
        previous = kwargs["lifecycle"][-1]
        if not previous.policy.requires_turn_pro or not facts["births"]:
            return turn_pro(**kwargs)
        from beta_engine.domain.players.turn_pro_model import traits_from_world

        world = kwargs["world"]
        countries = {p.player_id: p.country_code for p in world.players}
        countries.update(_countries(facts["births"]))
        return week.native_turn_pro_decisions(
            tour_state=kwargs["state"], predecessor=previous, countries=countries,
            traits_by_player=traits_from_world(world),
            **{k: kwargs[k] for k in ("checkpoint", "target", "submissions", "seed", "model")},
        )

    stack.enter_context(patch.object(week, "_native_turn_pro", with_countries))
    stack.enter_context(patch.object(week, "prepare_native_health_history", prepare))
    stack.enter_context(patch.object(week, "canonical_hash", history_hash))
    stack.enter_context(patch.object(week, "prepare_native_tour_week", transition))
    stack.enter_context(patch.object(bridge, "verify_calendar_native_birth_history", lambda **kw: _birth_proof(rt, **kw)))
