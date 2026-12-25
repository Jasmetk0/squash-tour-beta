"""Persistence, Saved publication and restore for the Run-calendar Tour adapter."""

import json

from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    calculate_tour_ranking,
    edition_results,
    effective_policy,
    parse_tour_json,
)
from beta_engine.infrastructure.db.models import CalendarTourAuthorityModel
from beta_engine.infrastructure.db.exact_text_digest import row_text_sha256

COMPONENT_KEY = "calendar_tour_authority"


def require_exhibition_timeline(session, run_id, branch_id):
    if session.get(CalendarTourAuthorityModel, (run_id, branch_id)):
        raise ValueError(
            "Configured Tour owns this timeline; use its Edition and Week Transition commands"
        )


def load_tour(session, *, run_id, branch_id, _repository=None):
    row = session.get(CalendarTourAuthorityModel, (run_id, branch_id))
    if row is None:
        return None
    from beta_engine.infrastructure.db.native_fork_source_projection import decoded_live_calendar_component
    state, fingerprint = decoded_live_calendar_component(_repository, run_id=run_id, branch_id=branch_id,
        kind=COMPONENT_KEY, raw=row.payload_json, parse=parse_tour_json, _with_fingerprint=True)
    if (state.run_id, state.branch_id, fingerprint) != (
        run_id,
        branch_id,
        row.fingerprint,
    ):
        raise ValueError("Native Tour SQLite identity/hash mismatch")
    return state


def put_tour(session, state):
    state = parse_tour_json(state.model_dump_json())
    row = session.get(CalendarTourAuthorityModel, (state.run_id, state.branch_id))
    if row is None:
        row = CalendarTourAuthorityModel(run_id=state.run_id, branch_id=state.branch_id)
        session.add(row)
    row.payload_json = state.model_dump_json()
    row.fingerprint = state.fingerprint
    session.flush()


def _turn_pro_replay_lifecycle(world, state, target):
    from beta_engine.application.calendar_initial_world import (
        derive_calendar_bootstrap_lifecycle,
    )
    from beta_engine.domain.players.calendar_lifecycle import calendar_lifecycle_history
    from beta_engine.domain.tournaments.calendar_tour import (
        lifecycle_calendars,
        tour_turn_pro_decisions,
    )

    return calendar_lifecycle_history(
        derive_calendar_bootstrap_lifecycle(world),
        target,
        tuple(s for a in state.editions for s in a.submissions),
        effective_calendars=lifecycle_calendars(state),
        turn_pro=tour_turn_pro_decisions(state),
    )[-1]


def _verified_turn_pro_model(transition, receipt):
    impact = receipt.result.get("impact", {})
    recorded = [d.model_dump(mode="json") for d in transition.turn_pro_decisions]
    model = transition.turn_pro_model
    if impact.get("turn_pro_decisions", []) != recorded or impact.get(
        "turn_pro_model"
    ) != (None if model is None else model.model_dump(mode="json")):
        raise ValueError("Turn Pro decisions differ from the confirmed transition impact")
    return model


def _verify_turn_pro_receipt(transition, receipt, world=None):
    """Bind a transition's Turn Pro evidence to its confirmed command receipt.

    Separates three proofs. (1) DTO consistency: the stored decisions and model equal
    the receipt's authoritative impact. (2) Mathematical replay: every positive
    decision recomputes from the recorded model, the prospect's own recorded
    observation and the command seed. (3) Physical origin of the observation (that
    it derives from the player's real attributes) is NOT provable on this older
    path, which keeps no earlier-week sporting records; the native replay proves it.
    Transitions recorded without decision evidence keep their genuine historical
    reader and are accepted as recorded.
    """
    from beta_engine.domain.players.sport_rng_v3 import world_stream

    stream = world_stream(world)
    model = _verified_turn_pro_model(transition, receipt)
    if any(d.sport_rng != stream for d in transition.turn_pro_decisions):
        raise ValueError("Turn Pro decision has a foreign RNG contract")
    historical = model is None or model.decision_evidence is None
    if historical and stream is not None:
        raise ValueError("Native v3 requires a Turn Pro evidence model")
    if historical:
        return
    from beta_engine.domain.players.turn_pro_model import (
        verify_turn_pro_decision_evidence,
    )

    seed = receipt.request.get("command", {}).get("seed")
    if type(seed) is not int:
        raise ValueError("Turn Pro replay requires the command seed")
    for decision in transition.turn_pro_decisions:
        verify_turn_pro_decision_evidence(decision, policy=model, seed=seed)


def _verify_pre_tour_turn_pro(state, checkpoint, world):
    """Every exhibition week before the Tour has exactly one recorded Turn Pro week."""
    if world is None:
        return
    pre = state.pre_tour_turn_pro
    exhibition = tuple(
        e
        for e in checkpoint.weekly_advances
        if e.schema_version in {"calendar_sporting_week_advance.v1", "calendar_sporting_week_advance.v4"}
    )
    if not world.lifecycle_policy.requires_turn_pro or not exhibition:
        if pre is not None:
            raise ValueError("Pre-Tour Turn Pro exists without a v87 exhibition history")
        return
    if pre is None:
        raise ValueError("v87 exhibition weeks lack their recorded Turn Pro evaluation")
    if tuple((w.command_id, w.seed, w.completed_week, w.target_week) for w in pre.weeks) != tuple(
        (e.command_id, e.seed, e.completed_week, e.target_week) for e in exhibition
    ):
        raise ValueError("Pre-Tour Turn Pro weeks differ from the signed exhibition history")
    for week, event in zip(pre.weeks, exhibition):
        if getattr(event, "turn_pro_model", None) is not None and (
                event.turn_pro_model != pre.model or event.turn_pro_decisions != week.decisions
                or event.fingerprint != week.sporting_advance_fingerprint
                or event.retired_player_ids != week.retired_player_ids
                or event.retired_without_turn_pro_player_ids != week.retired_without_turn_pro_player_ids):
            raise ValueError("Pre-Tour record differs from its signed weekly model/decisions")
    if any(
        (d.run_id, d.branch_id) != (state.run_id, state.branch_id) for d in pre.decisions
    ):
        raise ValueError("Pre-Tour Turn Pro decision has a foreign Run or Branch")
    if pre.model.decision_evidence is not None:
        from beta_engine.domain.players.turn_pro_model import (
            verify_turn_pro_decision_evidence,
        )

        for week in pre.weeks:
            for decision in week.decisions:
                verify_turn_pro_decision_evidence(decision, policy=pre.model, seed=week.seed)


def verify_tour(state, checkpoint, world=None, *, _native_payload=None):
    from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot

    if isinstance(checkpoint, FaxSportingRoot):
        from beta_engine.application.fax_native_opening import verify_root

        if state is None or not _native_payload:
            raise ValueError("Missing coupled FAX opening Tour")
        verify_root(state, checkpoint, world, _native_payload)
        return
    if (
        state is not None
        and state.opening_finals_race is not None
        and not isinstance(
            getattr(checkpoint, "competition_root", None), FaxSportingRoot
        )
    ):
        raise ValueError("Opening Race requires its FAX root")
    if (
        checkpoint is not None
        and checkpoint.schema_version in {"calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13"}
    ):
        if _native_payload is None:
            raise ValueError("Native competition requires its complete Signed payload")
        from beta_engine.infrastructure.db.calendar_native_competition import (
            verify_competition_payload,
        )

        component = _native_payload.get("content", {}).get(COMPONENT_KEY, {})
        if (
            state is None
            or state.checkpoint_fingerprint != checkpoint.fingerprint
            or state.fingerprint != component.get("fingerprint")
            or state.model_dump(mode="json") != component.get("state")
        ):
            raise ValueError("Native competition lacks its coupled Tour owner")
        verify_competition_payload(_native_payload, checkpoint)
        return
    if (
        checkpoint is not None
        and checkpoint.schema_version == "calendar_sporting_checkpoint.v11"
    ):
        if _native_payload is None:
            raise ValueError(
                "Native birth checkpoint requires coupled Tour transition receipt authority"
            )
        from beta_engine.infrastructure.db.calendar_native_tour import (
            verify_native_tour,
        )

        verify_native_tour(state, checkpoint, world, payload=_native_payload)
        return
    if state is None:
        if checkpoint and (
            any(e.schema_version.endswith(".v2") for e in checkpoint.weekly_advances)
            or any(
                e.schema_version == "calendar_followup_knockout.v5"
                for e in checkpoint.tournaments
            )
        ):
            raise ValueError("Official native sporting advance lacks Tour authority")
        return
    if checkpoint is None or (
        state.run_id,
        state.branch_id,
        state.week.ordinal,
        state.checkpoint_fingerprint,
    ) != (
        checkpoint.run_id,
        checkpoint.branch_id,
        checkpoint.week.ordinal,
        checkpoint.fingerprint,
    ):
        raise ValueError(
            "Tour authority differs from its actual population sporting owner"
        )
    _verify_pre_tour_turn_pro(state, checkpoint, world)
    events = {e.tournament_id: e for e in checkpoint.tournaments}
    sources = {a.edition.edition_id: a for a in state.editions}
    confirmations = {}
    for receipt in state.receipts:
        command = receipt.request.get("command", {})
        if not isinstance(command, dict):
            raise TypeError("Malformed Tour command receipt")
        if (
            (command.get("command_id"), command.get("action"))
            != (receipt.command_id, receipt.result.get("action"))
            or receipt.result.get("command_id") != receipt.command_id
            or receipt.request.get("explicit_confirmation") is not True
        ):
            raise ValueError("Tour command receipt identity/confirmation is corrupt")
        if command.get("action") == "play":
            event = events.get(command.get("edition_id"))
            expected = (
                {
                    "fingerprint": event.fingerprint,
                    "winner_player_id": event.matches[-1].result.winner_player_id,
                    "prepared_awards": [
                        a.model_dump(mode="json") for a in event.prepared_awards
                    ],
                    "match_ids": [m.match_id for m in event.matches],
                }
                if event
                else None
            )
            played = receipt.result.get("played")
            if not isinstance(played, dict):
                raise ValueError("Tour play receipt lacks played evidence")
            actual = played.copy()
            actual.pop("checkpoint_fingerprint", None)
            if actual != expected:
                raise ValueError(
                    "Tour play receipt differs from actual MatchEngine results"
                )
        action = command.get("action")
        authority = sources.get(command.get("edition_id"))
        if action == "confirm-result":
            confirmations.setdefault(command.get("edition_id"), []).append(receipt)
        if action == "approve" and (
            authority is None
            or authority.field is None
            or receipt.result.get("approved_field")
            != authority.field.model_dump(mode="json")
        ):
            raise ValueError("Tour approval receipt differs from canonical Entry field")
        if action == "draw" and (
            authority is None
            or authority.draw is None
            or receipt.result.get("draw") != authority.draw.model_dump(mode="json")
            or command.get("seed") != authority.draw_seed
            or receipt.command_id != authority.draw_command_id
        ):
            raise ValueError("Tour draw receipt differs from canonical injected draw")
    for authority in state.editions:
        if (
            authority.edition.week.calendar.weeks_per_year,
            authority.edition.week.calendar.start_year,
            authority.edition.week.calendar.season_start_year_week,
        ) != (
            state.week.calendar.weeks_per_year,
            state.week.calendar.start_year,
            state.week.calendar.season_start_year_week,
        ):
            raise ValueError("Edition has a foreign Run calendar")
        if any(
            (s.run_id, s.branch_id) != (state.run_id, state.branch_id)
            for s in authority.submissions
        ):
            raise ValueError("Edition has foreign Entry sources")
        if authority.tournament_fingerprint:
            event = events.get(authority.edition.edition_id)
            if event is None or event.source_saved_head != authority.played_saved_head:
                raise ValueError(
                    "Edition lacks authentic played event and Saved origin"
                )
            results = edition_results(authority, event)
            if event.schema_version == "native_canonical_tournament_result.v2" or (
                results and getattr(results[0], "schema_version", None) in {
                    "calendar_terminal_edition_result.v1", "calendar_terminal_edition_result.v2"
                }
            ):
                receipts = confirmations.get(authority.edition.edition_id, [])
                if authority.result_confirmed != bool(receipts) or len(receipts) > 1 or (
                    receipts and receipts[0].result.get("results") != [r.model_dump(mode="json") for r in results]
                ):
                    raise ValueError("Confirmation differs from actual Edition results")
    advances = {e.command_id: e for e in checkpoint.weekly_advances}
    if {
        e.command_id
        for e in checkpoint.weekly_advances
        if e.schema_version
        in {
            "calendar_sporting_week_advance.v2",
            "calendar_sporting_week_advance.v3",
        }
    } != {t.command_id for t in state.transitions}:
        raise ValueError(
            "Official sporting advances and Week Transition receipts differ"
        )
    for i, transition in enumerate(state.transitions):
        receipt = next(
            (r for r in state.receipts if r.command_id == transition.command_id), None
        )
        impact = receipt.result.get("impact") if receipt else None
        if not isinstance(impact, dict):
            raise TypeError("Tour transition receipt lacks its authoritative impact")
        if (
            receipt is None
            or receipt.result.get("impact", {}).get("ranking")
            != state.rankings[i + 1].model_dump(mode="json")
            or receipt.result.get("impact", {}).get("ranking_fingerprint")
            != transition.ranking_fingerprint
            or receipt.result.get("impact", {}).get("target_week")
            != transition.target_week.model_dump(mode="json")
        ):
            raise ValueError(
                "Tour transition receipt differs from authoritative publication"
            )
        expected_public = {
            "kind": (
                "season_transition_completed"
                if transition.completed_week.season_index
                != transition.target_week.season_index
                else "week_transition_completed"
            ),
            "week": transition.target_week.model_dump(mode="json"),
            "ranking_fingerprint": transition.ranking_fingerprint,
            "source_command_id": transition.command_id,
            "announced_edition_ids": [
                a.edition.edition_id
                for a in state.editions
                if a.edition.announcement_week.ordinal == transition.target_week.ordinal
            ],
        }
        if world is not None and world.lifecycle_policy.requires_turn_pro:
            from beta_engine.domain.tournaments.calendar_tour import (
                turn_pro_public_fields,
            )

            expected_public.update(
                turn_pro_public_fields(
                    transition.turn_pro_decisions,
                    _turn_pro_replay_lifecycle(world, state, transition.target_week),
                    transition.target_week,
                )
            )
        _verify_turn_pro_receipt(transition, receipt, world)
        if transition.public_event != expected_public:
            raise ValueError(
                "Public Week Transition event differs from effective announcements/ranking"
            )
        event = advances.get(transition.command_id)
        if (
            event is None
            or event.schema_version
            != (
                "calendar_sporting_week_advance.v3"
                if transition.completed_week.season_index
                != transition.target_week.season_index
                else "calendar_sporting_week_advance.v2"
            )
            or event.fingerprint != transition.sporting_advance_fingerprint
            or event.target_week != transition.target_week
            or event.policy
            != effective_policy(state, transition.completed_week).development
        ):
            raise ValueError("Official transition lacks coupled development evidence")
        sporting = impact.get("sporting")
        if (
            not isinstance(sporting, dict)
            or sporting.get("advance") != event.model_dump(mode="json")
            or sporting.get("advance_fingerprint") != event.fingerprint
        ):
            raise ValueError(
                "Tour transition receipt differs from actual sporting development"
            )
        if world is not None:
            from beta_engine.domain.players.calendar_sporting_week import (
                age_in_run_years,
            )

            ages = tuple(
                sorted(
                    (p.player_id, int(age_in_run_years(p, transition.target_week)))
                    for p in world.players
                )
            )
            retired = tuple(
                pid
                for pid, age in ages
                if age >= world.lifecycle_policy.automatic_retirement_age
            )
            if (transition.ages, transition.retired_player_ids) != (ages, retired):
                raise ValueError(
                    "Transition lifecycle differs from authentic birth identities/policy"
                )
        # Rebuild each publication from actual immutable point sources and the
        # then-effective policy. Never take stored snapshot totals as inputs.
        replay_lifecycle = None
        if world is not None and world.lifecycle_policy.requires_turn_pro:
            # v87 rosters come from Turn Pro: rebuild the lifecycle from the
            # original World, actual applications and the recorded decisions.
            replay_lifecycle = _turn_pro_replay_lifecycle(world, state, transition.target_week)
        elif any(t.turn_pro_decisions or t.turn_pro_model for t in state.transitions):
            raise ValueError(
                "Turn Pro evidence requires the original World with the v87 lifecycle policy"
            )
        prefix = state.model_copy(update={"rankings": state.rankings[: i + 1]})
        expected = calculate_tour_ranking(
            prefix,
            checkpoint,
            target=transition.target_week,
            retired=transition.retired_player_ids,
            lifecycle=replay_lifecycle,
        )
        if expected != state.rankings[i + 1]:
            raise ValueError(
                "Official ranking does not rebuild from authoritative Edition results"
            )


def decode_authenticated_tour(payload, *, run_id, branch_id):
    """Project ONLY the exact payload already authenticated by the repository.

    Internal to repository projections/Save, after its full immutable
    lineage/component/physical-source gate. This is not an alternative validator
    for raw JSON, live state or new Save candidates. Return a freshly decoded
    value, never a shared mutable object or a cached physical-source proof.
    """
    component = payload.get("content", {}).get(COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"state", "fingerprint"}:
        raise ValueError("Malformed authenticated Saved Tour projection")
    state = parse_tour_json(json.dumps(component["state"]))
    if (state.run_id, state.branch_id, state.fingerprint) != (
        run_id, branch_id, component["fingerprint"],
    ):
        raise ValueError("Authenticated Saved Tour projection identity/hash changed")
    return state


def saved_tour(
    payload, *, run_id, branch_id, checkpoint=None, _verified_competition=None
):
    component = payload.get("content", {}).get(COMPONENT_KEY)
    if component is None:
        verify_tour(None, checkpoint)
        return None
    if not isinstance(component, dict) or set(component) != {"state", "fingerprint"}:
        raise ValueError("Malformed Saved native Tour component")
    state = parse_tour_json(json.dumps(component["state"]))
    if (state.run_id, state.branch_id, state.fingerprint) != (
        run_id,
        branch_id,
        component["fingerprint"],
    ):
        raise ValueError("Saved native Tour identity/hash mismatch")
    if checkpoint is None:
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
            parse_checkpoint_json,
        )

        raw = payload.get("content", {}).get("calendar_player_sporting_checkpoint")
        if raw is None:
            raise ValueError("Saved Tour lacks sporting checkpoint")
        checkpoint = parse_checkpoint_json(json.dumps(raw["state"]))
        if checkpoint.fingerprint != raw["fingerprint"]:
            raise ValueError("Saved sporting owner fingerprint mismatch")
    from beta_engine.infrastructure.db.initial_world_state import (
        load_saved_initial_world,
    )

    if (
        checkpoint is not _verified_competition
        or checkpoint is None
        or checkpoint.schema_version not in {"calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13"}
    ):
        verify_tour(
            state,
            checkpoint,
            load_saved_initial_world(payload, run_id=run_id, branch_id=branch_id),
            _native_payload=payload,
        )
    elif state.checkpoint_fingerprint != checkpoint.fingerprint:
        raise ValueError("Verified native competition differs from coupled Tour")
    from beta_engine.infrastructure.db.player_lifecycle_state import (
        load_saved_lifecycle,
    )

    life = load_saved_lifecycle(payload, run_id=run_id, branch_id=branch_id)
    if not life or (life[-1].week.ordinal, life[-1].fingerprint) != (
        state.week.ordinal,
        state.lifecycle_fingerprint,
    ):
        raise ValueError("Saved native Tour lacks its coupled lifecycle owner")
    return state


def capture_tour(
    session, payload, *, run_id, branch_id, _defer_full_verification: bool = False,
    _authenticated_prefix=None, _repository=None, _origin_cache=None,
):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        load_checkpoint,
    )

    state = load_tour(session, run_id=run_id, branch_id=branch_id, _repository=_repository)
    if state is not None and state.schema_version == 'calendar_tour_authority.v5':
        from beta_engine.infrastructure.db.tournament_application_submissions import TournamentApplicationSubmissionStore

        actual = {item.fingerprint for item in TournamentApplicationSubmissionStore(session).list(
            run_id=run_id, branch_id=branch_id,
        ) if item.schema_version.endswith('.v2')}
        expected = {item.fingerprint for authority in state.editions for item in authority.submissions}
        if actual != expected:
            raise ValueError('Tour Save submissions differ from actual production Entry authority')
    from beta_engine.infrastructure.db.initial_world_state import get_initial_world

    if not _defer_full_verification:
        verify_tour(
            state,
            load_checkpoint(session, run_id=run_id, branch_id=branch_id),
            get_initial_world(session, run_id=run_id, branch_id=branch_id),
        )
    # The standalone Saved component validator does not inspect pre-play
    # origin revisions. This independent live-origin guard is always required.
    prefix = (
        _authenticated_prefix if state is not None and _authenticated_prefix is not None
        and state.schema_version == _authenticated_prefix.schema_version == 'calendar_tour_authority.v5'
        else None
    )
    verify_tour_origins(session, state, _verified_global_prefix=prefix,
        _origin_cache=_origin_cache)
    if state:
        from beta_engine.domain.run_packages import canonical_hash
        body = state.model_dump(mode="json")
        payload["content"][COMPONENT_KEY] = {
            "fingerprint": canonical_hash(body),
            "state": body,
        }
        from beta_engine.infrastructure.db.player_lifecycle_state import (
            load_saved_lifecycle,
        )

        if not _defer_full_verification:
            life = load_saved_lifecycle(payload, run_id=run_id, branch_id=branch_id)
            if not life or life[-1].fingerprint != state.lifecycle_fingerprint:
                raise ValueError("Tour Save lacks its coupled current lifecycle")
    return state


def restore_tour(
    session,
    *,
    current_payload,
    target_payload,
    run_id,
    branch_id,
    _validated_states=None,
):
    if _validated_states is None:
        current = saved_tour(current_payload, run_id=run_id, branch_id=branch_id)
        target = saved_tour(target_payload, run_id=run_id, branch_id=branch_id)
    else:
        # Only accepted from the same transaction's authenticated Saved lineage.
        # The exact live Tour must still match its previously signed owner.
        current, target = _validated_states
    if load_tour(session, run_id=run_id, branch_id=branch_id) != current:
        raise ValueError("Live Tour differs from current Saved HEAD")
    row = session.get(CalendarTourAuthorityModel, (run_id, branch_id))
    if row:
        session.delete(row)
        session.flush()
    if target:
        put_tour(session, target)


def borrow_origin_projection_values(repository, proofs):
    """Borrow immutable decode values only; never copy physical/math proofs."""
    if repository is not None:
        with repository._revision_validation_lock:
            proofs['_global_origin_inputs'] = dict(getattr(repository, '_origin_projection_values', {}))


def retain_origin_projection_values(repository, proofs):
    """Keep bounded JSON after context success; every lookup hashes actual bytes."""
    values = proofs.get('_global_origin_inputs')
    if repository is None or not values:
        return
    with repository._revision_validation_lock:
        cache = getattr(repository, '_origin_projection_values', None)
        if cache is None:
            cache = repository._origin_projection_values = {}
        for key, value in values.items():
            if type(value[1]) is not str and type(value[1]) is not _SplitOriginJSON:
                continue  # walk-private derived values are never retained
            cache.pop(key, None)
            cache[key] = value
        # Reserve at most 4 MiB of the existing 32 MiB retained JSON budget
        # for compact played-origin inputs. Large whole-Tour projections must
        # not evict these small, repeatedly read historical values first.
        compact = [key for key in cache if _is_compact_played_origin(key)]
        compact_bytes = sum(cache[key][0] for key in compact)
        for key in compact:
            if compact_bytes <= _MAX_RETAINED_PLAYED_ORIGIN_BYTES:
                break
            compact_bytes -= cache.pop(key)[0]
        while len(cache) > 128 or sum(value[0] for value in cache.values()) > 32 * 1024 * 1024:
            oldest_full = next((key for key in cache if not _is_compact_played_origin(key)), None)
            cache.pop(oldest_full if oldest_full is not None else next(iter(cache)))


def _origin_projection(payload, *, with_health=False):
    content = payload.get('content', {})
    return {
        'run': payload.get('run'), 'branch': payload.get('branch'),
        'content': {
            COMPONENT_KEY: content.get(COMPONENT_KEY, {}),
            'calendar_player_sporting_checkpoint': {
                'fingerprint': content.get('calendar_player_sporting_checkpoint', {}).get('fingerprint')
            },
            **({k: content[k] for k in ('run_prospect_source',) if k in content}),
            **({k: content[k] for k in ('player_health_state', 'initial_world', 'player_lifecycle') if with_health and k in content}),
        },
    }


# One read walk's private origin projections. Every revision's origin check
# revisits the played-head source of EVERY Edition plus its predecessors. With a
# budget below that working set (W9: seven ~5 MB Tour projections against 32 MB),
# LRU evicted each entry just before its next use and every check fully decoded
# a 100 MB source payload again. Retained values are JSON text only.
_MAX_WALK_ORIGIN_PROJECTION_BYTES = 256 * 1024 * 1024
_MAX_WALK_ORIGIN_PROJECTIONS = 256

_RECEIPTS_PATH = ('content', COMPONENT_KEY, 'state', 'receipts')


class _SplitOriginJSON(tuple):
    """``(rest, receipts)``: an origin projection retained as immutable JSON texts.

    ``receipts`` holds one JSON text per element of the Tour state's receipt
    list and ``rest`` the JSON text of the projection whose Tour state has the
    placeholder ``0`` in place of that list (keeping the key's position).
    Decoding ``rest`` and putting back the decoded receipt list yields a value
    equal to the projection. The receipts are ~86 % of a W16 projection; a
    reader that needs only the run calendar, fingerprints, Editions or prospect
    source decodes ``rest`` alone. Only this module constructs it.
    """

    __slots__ = ()


def _receipt_texts(projection, payload_text):
    """One JSON text per receipt of the projection's Tour state, or None.

    When ``payload_text`` (the actual stored text the projection was decoded
    from) has a canonical-text proof with a layout of the receipt list, each
    receipt's exact proven span is used: it is the canonical encoding of that
    decoded element, so it decodes to an equal value without encoding it again.
    """
    content = projection.get('content') if type(projection) is dict else None
    component = content.get(COMPONENT_KEY) if type(content) is dict else None
    state = component.get('state') if type(component) is dict else None
    receipts = state.get('receipts') if type(state) is dict else None
    if type(receipts) is not list:
        return None
    if type(payload_text) is str:
        from beta_engine.infrastructure.db.canonical_text import PROOFS, span_items

        proof = PROOFS.lookup(payload_text)
        texts = span_items(proof, _RECEIPTS_PATH) if proof is not None else None
        if texts is not None and len(texts) == len(receipts):
            return texts
    return tuple(json.dumps(receipt) for receipt in receipts)


def _encoded_size(text):
    return len(text) if text.isascii() else len(text.encode('utf-8'))


def _retain_origin_projection(cache, key, projection, payload_text=None):
    texts = _receipt_texts(projection, payload_text)
    if texts is None:
        encoded = json.dumps(projection)
        size = len(encoded.encode('utf-8'))
    else:
        component = projection['content'][COMPONENT_KEY]
        rest = {**projection, 'content': {**projection['content'], COMPONENT_KEY: {
            **component, 'state': {**component['state'], 'receipts': 0}}}}
        encoded = _SplitOriginJSON((json.dumps(rest), texts))
        size = _encoded_size(encoded[0]) + sum(_encoded_size(text) for text in texts)
    if size <= _MAX_WALK_ORIGIN_PROJECTION_BYTES:
        cache.pop(key, None)
        cache[key] = (size, encoded)
        while (len(cache) > _MAX_WALK_ORIGIN_PROJECTIONS
               or sum(v[0] for v in cache.values()) > _MAX_WALK_ORIGIN_PROJECTION_BYTES):
            cache.pop(next(iter(cache)))


def remember_verified_origin_projection(row, payload, cache):
    """Only the physical gate may seed its just-validated owned JSON value.

    Its caller binds that value to the complete actual row signature first.
    Retain immutable JSON; later readers still hash every actual raw byte.
    This grants no source authority. A Save keeps its map private until all
    source/ownership gates and the transaction have completed successfully.
    """
    from beta_engine.infrastructure.db.exact_text_digest import unloaded_column

    key = (row.run_id, row.branch_id, row.revision_id,
        row_text_sha256(row, 'payload_json'), False)
    # ``payload`` is the decode of exactly this loaded text (the caller's
    # binding above); its proven spans may supply the receipt texts.
    text = None if unloaded_column(row, 'payload_json') else row.payload_json
    _retain_origin_projection(cache, key, _origin_projection(payload), text)


def _decoded_projection(encoded, receipts_out):
    """A fresh decode of one retained projection.

    With ``receipts_out`` (a list) a split projection's receipt texts are
    appended to it instead of being decoded: the returned Tour state then has
    no ``receipts`` key at all, so no reader can mistake it for the actual list.
    """
    if type(encoded) is str:
        return json.loads(encoded)
    projection = json.loads(encoded[0])
    state = projection['content'][COMPONENT_KEY]['state']
    if receipts_out is not None:
        del state['receipts']
        receipts_out.append(encoded[1])
    else:
        state['receipts'] = [json.loads(text) for text in encoded[1]]
    return projection


def _origin_inputs(row, cache, *, with_health=False, _decode_tour=True, _receipts_out=None):
    """Decode a narrow source projection, never a physical validation proof.

    ``_receipts_out`` (a list, only with ``_decode_tour=False``) asks for the
    Tour receipts as their retained JSON texts, appended to the list, when
    this projection is retained split; see ``_decoded_projection`` and
    ``origin_receipts_are_prefix``. Otherwise nothing is appended and the
    returned projection is the complete one.
    """
    if _receipts_out is not None and _decode_tour:
        raise TypeError('Decoding the origin Tour requires its decoded receipts')
    if cache is None:
        payload = json.loads(row.payload_json)
        component = payload.get('content', {}).get(COMPONENT_KEY, {})
        return payload, parse_tour_json(json.dumps(component['state'])) if component and _decode_tour else None
    key = (row.run_id, row.branch_id, row.revision_id,
        row_text_sha256(row, 'payload_json'), with_health)
    known = cache.get(key)
    if known is not None:
        cache.pop(key)
        cache[key] = known
        # Retain immutable JSON only. Each caller gets fresh values/models and
        # cannot mutate another source read or poison a subsequent cache hit.
        projection = _decoded_projection(known[1], _receipts_out)
        component = projection['content'].get(COMPONENT_KEY, {})
        origin = parse_tour_json(json.dumps(component['state'])) if component and _decode_tour else None
        return projection, origin
    text = row.payload_json
    payload = json.loads(text)
    content = payload.get('content', {})
    component = content.get(COMPONENT_KEY, {})
    origin = parse_tour_json(json.dumps(component['state'])) if component and _decode_tour else None
    projection = _origin_projection(payload, with_health=with_health)
    _retain_origin_projection(cache, key, projection, text)
    return projection, origin


_ORIGIN_RECEIPT_VALUES = ("origin-receipt-values",)
# Decoded receipts of one walk, by exact JSON text: each distinct text is
# decoded once instead of once per origin row that contains it.
_MAX_WALK_RECEIPT_VALUE_CHARACTERS = 32 * 1024 * 1024
_UNKNOWN = object()


class _ReceiptValues:
    """Walk-private decodes of receipt texts (never retained across requests)."""

    __slots__ = ("characters", "values")

    def __init__(self):
        self.values = {}
        self.characters = 0

    def decoded(self, text):
        value = self.values.get(text, _UNKNOWN)
        if value is not _UNKNOWN:
            return value
        value = json.loads(text)
        if len(text) <= _MAX_WALK_RECEIPT_VALUE_CHARACTERS:
            self.values[text] = value
            self.characters += len(text)
            while self.characters > _MAX_WALK_RECEIPT_VALUE_CHARACTERS:
                oldest = next(iter(self.values))
                del self.values[oldest]
                self.characters -= len(oldest)
        return value


def origin_receipts_are_prefix(cache, texts, expected):
    """``[json.loads(t) for t in texts] == expected[:len(texts)]``, decoding each text once.

    ``texts`` are receipt JSON texts that ``_origin_inputs`` appended to its
    ``_receipts_out``; ``expected`` are the JSON values to compare with. The
    decoded values are private to this comparison: they are only compared and
    never returned, so no caller can mutate them. Within one walk's private
    origin cache, the decode of an identical text is reused (bounded).
    """
    if len(texts) > len(expected):
        return False
    holder = cache.pop(_ORIGIN_RECEIPT_VALUES, None)
    if holder is None or type(holder[1]) is not _ReceiptValues:
        holder = (0, _ReceiptValues())
    cache[_ORIGIN_RECEIPT_VALUES] = holder  # most recently used; no bytes counted
    values = holder[1]
    return all(values.decoded(text) == expected[index] for index, text in enumerate(texts))


_PLAYED_ORIGIN_AUTHORITIES = ("played-origin-authorities",)
_COMPACT_PLAYED_ORIGIN_TAG = "played-origin-json"
_MAX_RETAINED_PLAYED_ORIGIN_BYTES = 4 * 1024 * 1024


def _is_compact_played_origin(key):
    # The original projection key has five fields. This six-field namespace
    # cannot collide with any Run/Branch/revision/health projection key.
    return len(key) == 6 and key[0] == _COMPACT_PLAYED_ORIGIN_TAG


def _played_origin_authority(row, cache, edition_id):
    """Run clock and strict pre-play Edition authority of one actual played origin.

    The complete source is independently authenticated; strictly decode the one
    pre-play authority needed. Every Tour origin check of a lineage walk asks
    again for each Edition's played origin. Within ONE walk's private origin
    cache, the result for the same exact row bytes (signature-bound projection
    key) and Edition is reused: the authority is a frozen model and the clock is
    returned as a fresh decode. Across requests retain only bounded compact JSON
    inputs, not models or proofs; the strict authority decoder runs on each new
    walk. Every lookup still binds the actual row text and every caller still
    performs its full origin comparisons.
    """
    memo = None
    key = None
    compact_key = None
    if cache is not None:
        holder = cache.pop(_PLAYED_ORIGIN_AUTHORITIES, None) or (0, {})
        cache[_PLAYED_ORIGIN_AUTHORITIES] = holder  # most recently used; no bytes counted
        memo = holder[1]
        key = (row.run_id, row.branch_id, row.revision_id,
            row_text_sha256(row, 'payload_json'), edition_id)
        compact_key = (_COMPACT_PLAYED_ORIGIN_TAG, *key)
        known = memo.get(key)
        if known is not None:
            # Keep the source projection as recently used as a direct read would,
            # so the bounded cross-request retention keeps the same entries.
            projection_key = key[:4] + (False,)
            if projection_key in cache:
                cache[projection_key] = cache.pop(projection_key)
            if compact_key in cache:
                cache[compact_key] = cache.pop(compact_key)
            return json.loads(known[0]), known[1]

    # Reuse only raw JSON derived from the exact complete actual row bytes,
    # never a prior validation result or a shared mutable Pydantic model.
    # Run, Branch, revision, full text SHA-256 and Edition all bind this key.
    compact = cache.pop(compact_key, None) if cache is not None else None
    if compact is not None:
        cache[compact_key] = compact
        run_calendar, edition = json.loads(compact[1])
    else:
        # The run calendar and Editions only; receipts of a split projection
        # stay undecoded.
        origin_payload, _ = _origin_inputs(row, cache, _decode_tour=False,
                                           _receipts_out=[] if cache is not None else None)
        run_calendar = origin_payload["run"]["run_calendar"]
        body = origin_payload.get('content', {}).get(COMPONENT_KEY, {}).get('state', {})
        edition = next((a for a in body.get('editions', [])
            if a.get('edition', {}).get('edition_id') == edition_id), None)
    frozen = CalendarEditionAuthority.model_validate_json(json.dumps(edition)) if edition else None
    if compact is None and cache is not None and frozen is not None:
        # Keep a compact decode input only after strict validation. The caller
        # still checks actual reachability, clock, draw and provenance.
        encoded = json.dumps((run_calendar, edition))
        size = len(encoded.encode("utf-8"))
        if size <= _MAX_RETAINED_PLAYED_ORIGIN_BYTES:
            cache[compact_key] = (size, encoded)
            while (len(cache) > _MAX_WALK_ORIGIN_PROJECTIONS
                   or sum(value[0] for value in cache.values()) > _MAX_WALK_ORIGIN_PROJECTION_BYTES):
                cache.pop(next(iter(cache)))
    if memo is not None:
        memo[key] = (json.dumps(run_calendar), frozen)
        while len(memo) > 4096:
            memo.pop(next(iter(memo)))
    return run_calendar, frozen


def _origin_source_row(session, revision_id):
    """One actual Saved origin row whose payload text is not loaded up front.

    An origin gate needs the row's identity fields and the SHA-256 of its stored
    payload text (the key of every origin projection/authority lookup). Inside a
    native read scope the physical reader of the current snapshot supplies that
    digest (Saved v2: the stored envelope and re-hashed nodes), exactly as for
    the lineage walk's deferred ancestors. A lookup that misses still reads the
    actual stored text from SQLite when it accesses ``payload_json``. Loading
    every played origin's complete text only to hash it kept each text alive in
    the snapshot's digest memo until the snapshot ended.
    """
    from sqlalchemy.orm import defer

    from beta_engine.infrastructure.db.models import BranchSavedRevisionModel

    return session.get(BranchSavedRevisionModel, revision_id,
                       options=[defer(BranchSavedRevisionModel.payload_json)])


def verify_tour_origins(session, state, *, _reachable_revision_ids=None, _origin_cache=None,
                        _verified_global_prefix=None):
    """Each played event must reference a Signed revision already owning its draw."""
    if state is None:
        return
    from beta_engine.infrastructure.db.models import (
        BranchSavedRevisionModel,
        RunBranchModel,
    )
    from beta_engine.infrastructure.db.native_fork_runtime_state import actual_saved_revision_reference

    branch = session.get(RunBranchModel, state.branch_id)
    revision_id = (
        branch.saved_head_revision_id
        if branch and branch.run_id == state.run_id
        else None
    )
    reachable = set()
    while revision_id:
        if revision_id in reachable:
            raise ValueError("Tour source Saved lineage contains a cycle")
        reachable.add(revision_id)
        row = actual_saved_revision_reference(session, state.run_id, revision_id)
        if row is None or row[1] != state.run_id:
            raise ValueError("Tour source Saved lineage is missing or foreign")
        revision_id = row[4]

    if _reachable_revision_ids is not None:
        # A historical fork may only inherit authorities already present at its
        # selected Saved boundary, even when the original Branch has moved on.
        reachable.intersection_update(_reachable_revision_ids)

    # A replayable embedded Draw is not proof of its physical historical origin.
    # Read actual bytes on every gate, including the authenticated-prefix path.
    from beta_engine.infrastructure.db.native_canonical_draw_origin import verify_canonical_draw_origins
    verify_canonical_draw_origins(session, state, reachable, cache=_origin_cache)

    if state.schema_version == "calendar_tour_authority.v3":
        first_source = None
        for index, receipt in enumerate(
            state.receipts[len(state.native_root_tour.receipts) :]
        ):
            command = receipt.request.get("command", {})
            source_id = command.get("expected_saved_head")
            row = session.get(BranchSavedRevisionModel, source_id)
            if (
                source_id not in reachable
                or row is None
                or (row.run_id, row.branch_id) != (state.run_id, state.branch_id)
            ):
                raise ValueError("Native transition Saved origin is missing or foreign")
            payload, _ = _origin_inputs(row, _origin_cache, with_health=True)
            content = payload.get("content", {})
            tour = content.get(COMPONENT_KEY, {})
            cp = content.get("calendar_player_sporting_checkpoint", {})
            if tour.get("fingerprint") != command.get(
                "expected_tour_fingerprint"
            ) or cp.get("fingerprint") != command.get(
                "expected_checkpoint_fingerprint"
            ):
                raise ValueError(
                    "Native command does not own its actual Saved Tour/checkpoint"
                )
            from beta_engine.infrastructure.db.run_prospect_source_state import (
                load_saved_run_prospect_source,
                validate_run_prospect_source_extension,
            )

            source = load_saved_run_prospect_source(payload, run_id=state.run_id)
            if source is None:
                raise ValueError(
                    "Native transition Saved origin lacks its prospect source"
                )
            if index == 0:
                from beta_engine.infrastructure.db.player_health_state import (
                    load_saved_health,
                )

                first_source = source
                if (
                    source_id != state.native_root_saved_head
                    or parse_tour_json(json.dumps(tour["state"]))
                    != state.native_root_tour
                    or len(
                        load_saved_health(
                            payload, run_id=state.run_id, branch_id=state.branch_id
                        )
                    )
                    != state.native_root_health_state_count
                ):
                    raise ValueError(
                        "Native root differs from its actual immutable Saved authority"
                    )
            else:
                validate_run_prospect_source_extension(first_source, source)
                first_source = source

    if state.schema_version in {"calendar_tour_authority.v4", "calendar_tour_authority.v5"}:
        prefix = _verified_global_prefix
        if prefix is not None and (
            state.schema_version != "calendar_tour_authority.v5"
            or prefix.schema_version != state.schema_version
            or (prefix.run_id, prefix.branch_id) != (state.run_id, state.branch_id)
            or prefix.competition_root_tour != state.competition_root_tour
            or prefix.competition_root_saved_head != state.competition_root_saved_head
            or state.receipts[:len(prefix.receipts)] != prefix.receipts
        ):
            raise ValueError("Verified global origin prefix differs from current history")
        if prefix is None:
            verify_tour_origins(
                session, state.competition_root_tour,
                _reachable_revision_ids=_reachable_revision_ids,
                _origin_cache=_origin_cache,
            )
        root_count = len(state.competition_root_tour.receipts)
        start = len(prefix.receipts) if prefix is not None else root_count
        expected_receipts = [receipt.model_dump(mode='json') for receipt in state.receipts]
        previous_source = None
        if start > root_count:
            previous_id = state.receipts[start - 1].request["command"]["expected_saved_head"]
            previous_row = _origin_source_row(session, previous_id)
            if previous_id not in reachable or previous_row is None or (
                previous_row.run_id, previous_row.branch_id
            ) != (state.run_id, state.branch_id):
                raise ValueError("Verified global prefix source is missing or foreign")
            from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source
            # Only its prospect source is read: a split projection's receipts
            # stay undecoded (appended to a list nobody reads).
            previous_payload, _ = _origin_inputs(previous_row, _origin_cache, _decode_tour=False,
                                                 _receipts_out=[] if _origin_cache is not None else None)
            previous_source = load_saved_run_prospect_source(previous_payload, run_id=state.run_id)
        for index, receipt in enumerate(state.receipts[start:], start=start - root_count):
            command = receipt.request["command"]
            source_id = command["expected_saved_head"]
            row = _origin_source_row(session, source_id)
            if (
                source_id not in reachable
                or row is None
                or (row.run_id, row.branch_id) != (state.run_id, state.branch_id)
            ):
                raise ValueError(
                    "Native competition Saved origin is missing or foreign"
                )
            receipt_texts = [] if index != 0 and _origin_cache is not None else None
            payload, origin = _origin_inputs(row, _origin_cache, _decode_tour=index == 0,
                                             _receipts_out=receipt_texts)
            content = payload.get("content", {})
            raw = content.get(COMPONENT_KEY, {})
            cp = content.get("calendar_player_sporting_checkpoint", {})
            from beta_engine.domain.calendar.run_calendar import RunCalendar

            source_clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
            if (
                command["action"] == "create-edition"
                and command["data"]["week"]["calendar"] != source_clock.to_metadata()
            ):
                raise ValueError(
                    "Native Edition calendar did not exist in its actual Saved origin"
                )
            if (
                command["action"] in {"transition", "season-transition"}
                and receipt.result["impact"]["target_week"]["calendar"]
                != source_clock.to_metadata()
            ):
                raise ValueError(
                    "Native transition horizon did not exist in its actual Saved origin"
                )
            if command["action"] not in {"next-slot", "next-match"} and cp.get("fingerprint") != command["expected_checkpoint_fingerprint"]:
                raise ValueError(
                    "Native competition does not own its actual Saved checkpoint"
                )
            if (
                command["action"]
                in {"play", "confirm-result", "transition", "season-transition"}
                and raw.get("fingerprint") != command["expected_tour_fingerprint"]
            ):
                raise ValueError(
                    "Native competition requires its actual Saved Tour authority"
                )
            # Configuration may share one Working Draft, but its Saved base must
            # already own a prefix of the actual confirmed predecessor receipts.
            # Physical source/component gates already authenticated this row.
            # Compare its actual receipt values; do not decode every unrelated
            # ranking snapshot again merely to inspect one immutable prefix.
            previous_receipts = expected_receipts[:root_count + index]
            if receipt_texts:
                # A split retained projection: the same comparison of its actual
                # receipt list, decoding each distinct receipt text once per walk.
                if not origin_receipts_are_prefix(_origin_cache, receipt_texts[0], previous_receipts):
                    raise ValueError(
                        "Native competition Saved origin is not its preceding history"
                    )
            else:
                actual_receipts = raw.get('state', {}).get('receipts')
                if (not isinstance(actual_receipts, list)
                    or actual_receipts != previous_receipts[:len(actual_receipts)]):
                    raise ValueError(
                        "Native competition Saved origin is not its preceding history"
                    )
            from beta_engine.infrastructure.db.run_prospect_source_state import (
                load_saved_run_prospect_source,
                validate_run_prospect_source_extension,
            )

            source = load_saved_run_prospect_source(payload, run_id=state.run_id)
            if index == 0:
                previous_source = source
                if (
                    source_id != state.competition_root_saved_head
                    or origin != state.competition_root_tour
                ):
                    raise ValueError(
                        "Native competition root differs from actual Saved origin"
                    )
            else:
                if previous_source is not None or source is not None:
                    validate_run_prospect_source_extension(previous_source, source)
                previous_source = source

    terminal_clocks = {}
    for receipt in state.receipts:
        if receipt.request.get("command", {}).get("action") == "confirm-result":
            for result in receipt.result.get("results", []):
                if result.get("schema_version") in {"calendar_terminal_edition_result.v1", "calendar_terminal_edition_result.v2"}:
                    terminal_clocks.setdefault(result["edition_id"], []).append(result["completed_week"]["calendar"])
    for authority in state.editions:
        if authority.canonical_binding is not None:
            # v4 binds the original Saved Calendar/Draw, which predates adoption.
            # Its physical source is verified above; the slot service separately
            # requires the adopted authority in the immediate Saved Tour.
            continue
        if not authority.played_saved_head:
            continue
        row = _origin_source_row(session, authority.played_saved_head)
        if (
            row is None
            or authority.played_saved_head not in reachable
            or (row.run_id, row.branch_id)
            != (
                state.run_id,
                state.branch_id,
            )
        ):
            raise ValueError("Edition played origin is missing or foreign")
        run_calendar, frozen = _played_origin_authority(row, _origin_cache, authority.edition.edition_id)
        # The terminal record's clock must have existed at actual play. An
        # extension/rehashed event cannot retroactively create publication time.
        if any(clock != run_calendar for clock in terminal_clocks.get(authority.edition.edition_id, ())):
            raise ValueError("Terminal result calendar did not exist in its actual played Saved origin")
        if (
            frozen is None
            or frozen.tournament_fingerprint is not None
            or frozen.edition != authority.edition
            or frozen.submissions != authority.submissions
            or frozen.field != authority.field
            or frozen.draw != authority.draw
            # All immutable pre-play provenance, including the exact frozen
            # ranking binding and creation source, must remain identical.
            # It is not enough that the seeded draw happens to look equal.
            or frozen.execution_fingerprint != authority.execution_fingerprint
            or frozen.draw_seed != authority.draw_seed
            or frozen.draw_command_id != authority.draw_command_id
        ):
            raise ValueError(
                "Edition/draw authority did not exist in the pre-play Saved revision"
            )
