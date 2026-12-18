"""Run-calendar-owned MatchEngine results and immutable Saved Revision projection.

No conversion to historical 61-week RankingWeek or legacy SimulationSlot keys.
A completed standalone exhibition is real sporting evidence, not a tournament,
published points, or an implicit Week Transition.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from beta_engine.domain.players.saved_calendar_match_evidence import (  # noqa: F401 - legacy exports
    COMPONENT_KEY,
    CalendarKnockoutMatch,
    CalendarMatchEvidence,
    CalendarOpeningKnockout,
    CalendarStandaloneMatch,
    _parse_calendar_match,
)
from beta_engine.domain.players.saved_calendar_match_evidence import (
    _parse_saved_calendar_match_evidence as _decode_saved_match_evidence,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.models import CalendarStandaloneMatchModel


def load_match_rows(session: Session, *, run_id: str, branch_id: str,
                    _verified_source=None) -> tuple[CalendarMatchEvidence, ...]:
    rows = session.scalars(
        select(CalendarStandaloneMatchModel)
        .where(CalendarStandaloneMatchModel.run_id == run_id,
               CalendarStandaloneMatchModel.branch_id == branch_id)
        .order_by(CalendarStandaloneMatchModel.match_id)
    ).all()
    states = []
    for row in rows:
        if _verified_source is not None:
            source = _verified_source
            expected = source.fingerprint
            if (
                (source.run_id, source.branch_id, source.match_id, source.command_id,
                 source.request_fingerprint, expected)
                == (run_id, branch_id, row.match_id, row.command_id,
                    row.request_fingerprint, row.fingerprint)
                and canonical_hash(json.loads(row.payload_json)) == expected
            ):
                # The caller authenticated this exact Saved root in its current
                # transaction. Hash actual live values and all physical scope
                # columns; never trust only the stored fingerprint column.
                states.append(source)
                continue
        state = _parse_calendar_match(row.payload_json)
        if (
            (state.run_id, state.branch_id, state.match_id, state.command_id,
             state.request_fingerprint, state.fingerprint)
            != (run_id, branch_id, row.match_id, row.command_id,
                row.request_fingerprint, row.fingerprint)
        ):
            raise ValueError("Calendar match SQLite identity/hash mismatch")
        states.append(state)
    return tuple(states)


def put_match(session: Session, state: CalendarMatchEvidence) -> None:
    if session.get(CalendarStandaloneMatchModel, (state.run_id, state.branch_id, state.match_id)):
        raise ValueError("Calendar match already exists")
    session.add(CalendarStandaloneMatchModel(
        run_id=state.run_id, branch_id=state.branch_id, match_id=state.match_id,
        command_id=state.command_id, request_fingerprint=state.request_fingerprint,
        fingerprint=state.fingerprint, payload_json=state.model_dump_json(),
    ))
    session.flush()


def replace_saved_knockout_with_prepared_awards(
    session: Session, *, original: CalendarOpeningKnockout, scored,
) -> None:
    """Atomic version promotion of one live row; never edits signed history."""
    existing = load_match_rows(
        session, run_id=original.run_id, branch_id=original.branch_id
    )
    if len(existing) != 1 or not isinstance(existing[0], CalendarOpeningKnockout):
        raise ValueError("Prepared awards require one unmodified, unscored knockout row")
    if existing[0].fingerprint != original.fingerprint:
        raise ValueError("Knockout changed since reviewed award source")
    if scored.knockout.fingerprint != original.fingerprint:
        raise ValueError("Prepared awards refer to another knockout")
    row = session.get(CalendarStandaloneMatchModel, (
        original.run_id, original.branch_id, original.match_id
    ))
    if row is None:
        raise ValueError("Prepared award source row disappeared")
    row.command_id = scored.command_id
    row.request_fingerprint = scored.request_fingerprint
    row.fingerprint = scored.fingerprint
    row.payload_json = scored.model_dump_json()
    session.flush()


def capture_saved_calendar_match(session: Session, payload: dict, *, run_id: str, branch_id: str,
                                 _defer_full_verification: bool = False,
                                 _authenticated_tour_prefix=None, _repository=None,
                                 _captured_checkpoint=None, _origin_cache=None,
                                 _signed_parent_checkpoint=None):
    states = load_match_rows(session, run_id=run_id, branch_id=branch_id)
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        capture_checkpoint,
    )
    checkpoint = capture_checkpoint(session, payload, states[0] if len(states) == 1 else None,
                       run_id=run_id, branch_id=branch_id,
                       _defer_full_verification=_defer_full_verification, _repository=_repository,
                       _previous_read=_captured_checkpoint,
                       _signed_parent_component=_signed_parent_checkpoint)
    from beta_engine.infrastructure.db.calendar_tour import capture_tour
    tour = capture_tour(session, payload, run_id=run_id, branch_id=branch_id,
                 _defer_full_verification=_defer_full_verification,
                 _authenticated_prefix=_authenticated_tour_prefix, _repository=_repository,
                 _origin_cache=_origin_cache)
    if states:
        # Exactly one operation-scoped completed standalone match in this slice.
        if len(states) != 1:
            raise ValueError("Calendar standalone match v1 supports exactly one match")
        state = states[0]
        payload["content"][COMPONENT_KEY] = {
            "fingerprint": state.fingerprint,
            "state": state.model_dump(mode="json"),
        }
    return (states[0] if states else None), checkpoint, tour


def _parse_saved_calendar_match_evidence(payload: dict, *, run_id: str, branch_id: str) -> CalendarMatchEvidence | None:
    # Preserve the legacy parser hook for proof-scope instrumentation.
    return _decode_saved_match_evidence(
        payload, run_id=run_id, branch_id=branch_id, _parse_match=_parse_calendar_match,
    )


def decode_prevalidated_calendar_sources(payload: dict, *, run_id: str, branch_id: str,
                                         _global_value_proofs=None, _repository=None):
    """Decode an ALREADY authenticated Saved HEAD without a redundant replay.

    INTERNAL ONLY: its caller MUST first pass these exact immutable payload bytes
    through repository._validated_branch_revision_state_in_session. That gate
    checks the signed hash, identity, ancestry and all sporting/Tour components;
    its content-digest keyed validation cache invalidates on any byte mutation.
    Use only for an authenticated Admin read or an atomically validated restore
    which has just checked BOTH immutable source payloads. Never use with raw
    history, public Viewer, a new/unverified Save candidate, or unknown JSON.
    A Save coordinator may decode its authenticated PREVIOUS Saved HEAD as a
    prefix; it must still fully validate the new candidate and every new event.
    Strictly decode each source (or bind a value from this same private full
    replay) and re-check its scope/fingerprint. Physical/source authority is
    unchanged; only redundant parsing and sporting replay are omitted.
    """
    evidence = _parse_saved_calendar_match_evidence(
        payload, run_id=run_id, branch_id=branch_id
    )
    from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        parse_checkpoint_json,
    )

    content = payload.get("content", {})
    # The lineage gate's existing proof of the exact text THIS payload object was
    # decoded from (see repositories, _saved_head_payload_proof); spans only.
    known_proof = (_global_value_proofs or {}).get('_saved_head_payload_proof')
    payload_proof = known_proof[1] if known_proof is not None and known_proof[0] is payload else None
    # Same identity binding: the physical signature of the bytes THIS payload
    # object was decoded from (see repositories, _saved_head_validation_signature).
    known_input = (_global_value_proofs or {}).get('_saved_head_validation_signature')
    exact_input = known_input[1] if known_input is not None and known_input[0] is payload else None
    cp_raw = content.get("calendar_player_sporting_checkpoint")
    checkpoint = None
    checkpoint_fingerprint = None
    if cp_raw is not None:
        if not isinstance(cp_raw, dict) or set(cp_raw) != {"fingerprint", "state"}:
            raise ValueError("Invalid prevalidated Saved sporting component")
        from beta_engine.infrastructure.db.calendar_native_competition import replayed_global_checkpoint_value
        checkpoint = replayed_global_checkpoint_value(
            payload, _global_value_proofs, run_id=run_id, branch_id=branch_id,
            _payload_proof=payload_proof,
        ) if _global_value_proofs is not None else None
        if (_repository is not None and isinstance(cp_raw.get('state'), dict)
            and cp_raw['state'].get('schema_version') == 'calendar_sporting_checkpoint.v13'):
            from beta_engine.infrastructure.db.canonical_text import span
            from beta_engine.infrastructure.db.calendar_sporting_checkpoint import decoded_checkpoint_body
            from beta_engine.infrastructure.db.native_fork_source_projection import decoded_global_checkpoint_component
            replayed = checkpoint

            def strict_decode(component):
                if replayed is not None:
                    return replayed
                state = component['state']
                # ``state`` is this authenticated payload's own decoded value.
                # Serializing it only to parse the same text back (the whole
                # multi-megabyte history, on every Tour read) builds the same
                # body twice; the strict per-part decode and the scope/hash
                # check after it are unchanged. Unusual bodies keep the round trip.
                if decoded_checkpoint_body(state):
                    return parse_checkpoint_json(None, _decoded=state, _json_decoded=True)
                return parse_checkpoint_json(json.dumps(state))

            checkpoint = decoded_global_checkpoint_component(
                _repository, cp_raw, run_id=run_id, branch_id=branch_id,
                decode=strict_decode,
                _component_text=(span(payload_proof, ("content", "calendar_player_sporting_checkpoint"))
                    if payload_proof is not None else None),
                _decoded_saved_json=True,
                _exact_input=exact_input,
            )
        elif checkpoint is None:
            checkpoint = parse_checkpoint_json(json.dumps(cp_raw["state"]))
        checkpoint_fingerprint = checkpoint.fingerprint
        if (checkpoint.run_id, checkpoint.branch_id, checkpoint_fingerprint) != (
            run_id, branch_id, cp_raw["fingerprint"]
        ):
            raise ValueError("Prevalidated Saved sporting scope/hash changed")

    tour_raw = content.get("calendar_tour_authority")
    tour = None
    if tour_raw is not None:
        if not isinstance(tour_raw, dict) or set(tour_raw) != {"fingerprint", "state"}:
            raise ValueError("Invalid prevalidated Saved Tour component")
        from beta_engine.infrastructure.db.calendar_native_competition import replayed_global_tour_value
        tour = replayed_global_tour_value(
            payload, _global_value_proofs, run_id=run_id, branch_id=branch_id,
            _payload_proof=payload_proof,
        ) if _global_value_proofs is not None else None
        if tour is None:
            tour = parse_tour_json(json.dumps(tour_raw["state"]))
        if (tour.run_id, tour.branch_id, tour.fingerprint) != (
            run_id, branch_id, tour_raw["fingerprint"]
        ):
            raise ValueError("Prevalidated Saved Tour scope/hash changed")
        if checkpoint is None or (
            tour.checkpoint_fingerprint != checkpoint_fingerprint
            or tour.week.ordinal != checkpoint.week.ordinal
        ):
            raise ValueError("Prevalidated Saved Tour sporting owner changed")
    return evidence, checkpoint, tour


def load_saved_calendar_match(payload: dict, *, run_id: str, branch_id: str, _sporting_component_proofs=None, _verified_global_prefix=None, _payload_proof=None) -> CalendarMatchEvidence | None:
    """Validate both the played MatchEngine evidence and the full Saved owner."""
    return load_saved_calendar_sources(payload,run_id=run_id,branch_id=branch_id,
        _sporting_component_proofs=_sporting_component_proofs,
        _verified_global_prefix=_verified_global_prefix,
        _payload_proof=_payload_proof)[0]


def _sporting_dependencies(content, opening, leaf):
    raw_checkpoint = content.get("calendar_player_sporting_checkpoint") or {}
    state = raw_checkpoint.get("state") if isinstance(raw_checkpoint, dict) else None
    schemas = {
        "calendar_sporting_checkpoint.v11",
        "calendar_sporting_checkpoint.v12",
        "calendar_sporting_checkpoint.v13",
    }
    dependencies = {}
    if isinstance(state, dict) and state.get("schema_version") in schemas:
        keys = ("calendar_tour_authority", "player_lifecycle", "player_health_state", "run_prospect_source")
        dependencies = {key: leaf(("content", key), content.get(key)) for key in keys}
    dependencies.update({key: leaf(("content", key), content.get(key)) for key in opening})
    return dependencies


def _match_root(payload, run_id, branch_id, proofs, leaf, key_hash):
    if proofs is None:
        return _parse_saved_calendar_match_evidence(payload, run_id=run_id, branch_id=branch_id)
    roots = proofs.setdefault("_opening_roots", {})
    key = key_hash({
        "run_id": run_id, "branch_id": branch_id,
        "run": leaf(("run",), payload.get("run")),
        "match": leaf(
            ("content", "calendar_standalone_match"),
            payload.get("content", {}).get("calendar_standalone_match"),
        ),
    })
    if key not in roots:
        roots[key] = _parse_saved_calendar_match_evidence(payload, run_id=run_id, branch_id=branch_id)
    return roots[key]


def load_saved_calendar_sources(payload: dict, *, run_id: str, branch_id: str,
                                _sporting_component_proofs=None,
                                _verified_saved_prefix=None, _verified_global_prefix=None,
                                _payload_proof=None):
    """Return the coupled sources, sharing only exact transaction-local proofs.

    ``_payload_proof`` may only be the canonical-text proof of the exact stored
    characters that ``payload`` was just decoded from (and is unmodified). It
    lets the private cache keys and the checkpoint decoder use the proven
    spans instead of re-encoding the multi-megabyte components; every value,
    validator and replay below is unchanged.
    """
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        saved_checkpoint,
    )
    from beta_engine.infrastructure.db.canonical_text import ProvenSpan, composite_proven_hash

    def leaf(path, value):
        return ProvenSpan(_payload_proof, path, value) if _payload_proof is not None else value

    def key_hash(value):
        return composite_proven_hash(value) if _payload_proof is not None else canonical_hash(value)
    from beta_engine.infrastructure.db.calendar_native_competition import opening_dependencies

    opening = opening_dependencies(payload.get("content", {}))
    # Exact content-addressed proof reuse is private to a single validated
    # lineage walk. Never retain it across requests/transactions. Tour authority
    # remains independently validated for each revision even on a sporting hit.
    key = None
    verified = None
    if _sporting_component_proofs is not None:
        content = payload.get('content', {})
        native_dependencies = _sporting_dependencies(content, opening, leaf)
        key = key_hash({'run_id':run_id,'branch_id':branch_id,'run':leaf(('run',),payload.get('run')),
            'components':{k:leaf(('content',k),content.get(k)) for k in ('initial_world','calendar_standalone_match','calendar_player_sporting_checkpoint')},
            'native_dependencies':native_dependencies})
        verified = _sporting_component_proofs.get(key)
    if verified is None:
        state = _match_root(payload, run_id, branch_id, _sporting_component_proofs, leaf, key_hash)
        checkpoint = saved_checkpoint(payload, state, run_id=run_id, branch_id=branch_id,
            _prefix_proofs=_sporting_component_proofs.setdefault('_prefixes',{}) if _sporting_component_proofs is not None else None,
            _verified_saved_prefix=_verified_saved_prefix, _verified_global_prefix=_verified_global_prefix,
            _payload_proof=_payload_proof)
        if key is not None:
            _sporting_component_proofs[key] = (state,checkpoint)
    else:
        state,checkpoint = verified
    from beta_engine.infrastructure.db.calendar_tour import saved_tour
    # The validation scope is ONE caller-owned Signed lineage walk. Many
    # successive revisions retain exactly the same native Tour and lifecycle
    # despite changing unrelated working or simulation components. Parsing
    # 1,000-player lifecycle and replaying every historical ranking for each
    # identical source adds seconds per revision after a physical restart.
    #
    # The proof cache keys the complete canonical inputs used by saved_tour:
    # run clock, world, played root, sporting, Tour and lifecycle. No cache
    # survives the request, and _validated_saved_revision_in_session still
    # independently checks every revision's signature, owner, bytes and ancestry.
    tour_proofs = (
        _sporting_component_proofs.setdefault("_verified_tour_sources", {})
        if _sporting_component_proofs is not None else None
    )
    tour_key = None
    if tour_proofs is not None:
        content = payload.get("content", {})
        tour_key = key_hash({
            **{k: leaf(("content", k), content.get(k)) for k in opening},
            "run_id": run_id,
            "branch_id": branch_id,
            "run": leaf(("run",), payload.get("run")),
            "world": leaf(("content", "initial_world"), content.get("initial_world")),
            "played_root": leaf(("content", "calendar_standalone_match"), content.get("calendar_standalone_match")),
            "sporting": leaf(("content", "calendar_player_sporting_checkpoint"), content.get("calendar_player_sporting_checkpoint")),
            "tour": leaf(("content", "calendar_tour_authority"), content.get("calendar_tour_authority")),
            "lifecycle": leaf(("content", "player_lifecycle"), content.get("player_lifecycle")),
            "health": leaf(("content", "player_health_state"), content.get("player_health_state")),
            "prospects": leaf(("content", "run_prospect_source"), content.get("run_prospect_source")),
        })
    if tour_proofs is not None and tour_key in tour_proofs:
        tour = tour_proofs[tour_key]
    else:
        tour = saved_tour(
            payload, run_id=run_id, branch_id=branch_id, checkpoint=checkpoint,
            **({"_verified_competition":checkpoint} if checkpoint is not None and checkpoint.schema_version in {"calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13"} else {}),
        )
        if tour_proofs is not None:
            tour_proofs[tour_key] = tour
    return state,checkpoint,tour


def restore_saved_calendar_match(
    session: Session, *, current_payload: dict, target_payload: dict,
    run_id: str, branch_id: str, _validated_saved_sources=None,
) -> None:
    # Ordinary callers keep strict full Saved source verification.
    # The repository restore coordinator may pass decoded inputs ONLY after
    # authenticating both exact Saved Revision payloads in the same transaction.
    # This avoids repeated source folds while preserving live-owner checks and
    # the independent post-restore capture/revalidation.
    if _validated_saved_sources is None:
        current = _parse_saved_calendar_match_evidence(
            current_payload, run_id=run_id, branch_id=branch_id,
        )
        target = _parse_saved_calendar_match_evidence(
            target_payload, run_id=run_id, branch_id=branch_id,
        )
    else:
        current, _current_checkpoint, _current_tour = _validated_saved_sources[0]
        target, _target_checkpoint, _target_tour = _validated_saved_sources[1]
    live = load_match_rows(session, run_id=run_id, branch_id=branch_id)
    if tuple(s.fingerprint for s in live) != (
        (current.fingerprint,) if current else ()
    ):
        raise ValueError("Live calendar match differs from current Saved head")
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        restore_checkpoint,
    )
    from beta_engine.infrastructure.db.calendar_tour import restore_tour
    restore_tour(session, current_payload=current_payload, target_payload=target_payload,
                 run_id=run_id, branch_id=branch_id,
                 _validated_states=(
                     (_validated_saved_sources[0][2], _validated_saved_sources[1][2])
                     if _validated_saved_sources is not None else None
                 ))
    restore_checkpoint(session, current_payload=current_payload, target_payload=target_payload,
                       current=current, target=target, run_id=run_id, branch_id=branch_id,
                       _validated_states=(
                           (_validated_saved_sources[0][1], _validated_saved_sources[1][1])
                           if _validated_saved_sources is not None else None
                       ))
    for state in live:
        session.delete(session.get(CalendarStandaloneMatchModel, (run_id, branch_id, state.match_id)))
    session.flush()
    if target is not None:
        put_match(session, target)
