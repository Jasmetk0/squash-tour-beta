"""Cross-check provenance, actual development rolls and played points, without writing a Run."""

from hashlib import blake2b
from types import SimpleNamespace

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.players.calendar_sporting_week import develop_and_recover, records_fingerprint
from beta_engine.domain.players.sporting import _roll
from beta_engine.domain.run_packages import canonical_hash


def edition_proof(a, b):
    # Pinned observations from V5_ONE_ID in 49181250025 / 151294422772.
    assert [a.source, b.source] == [
        "d3d65b9b79c27e26ebf6f4adf00398270e7846b92aeb46f44ab34ad6d3e94dfa",
        "e85ea6e5f3442a90a8f4ff6a4bef94e64c3d035cf702e1c8ab52d4a693328094",
    ]
    assert len(a.matches) == len(b.matches) == 51 and a.rallies == b.rallies == 2769
    assert a.slots[0].source_checkpoint_fingerprint == b.slots[0].source_checkpoint_fingerprint
    trace = []
    for side in (a, b):
        slot = side.slots[0]
        edition, = slot.authorities
        binding = edition.canonical_binding
        source = binding.saved_revision_id
        assert edition.edition.edition_id == "FAX-ACCEPT-WT-004"
        assert source == edition.created_saved_head == edition.played_saved_head
        assert all(m.source_saved_head == source for m in side.matches.values())
        match = slot.accepted[0]
        assert match.source_checkpoint_fingerprint == slot.snapshot_fingerprint
        assert match.result.rally_log.input_snapshot_hash == match.log_anchor_hash
        trace.append(dict(
            source=source, plan=binding.source_plan_fingerprint, binding=binding.fingerprint,
            execution=edition.execution_fingerprint, snapshot=slot.snapshot_fingerprint,
            request=match.request_fingerprint, anchor=match.log_anchor_hash, checkpoint=side.source,
        ))
    assert all(trace[0][key] != trace[1][key] for key in trace[0])
    assert set(a.matches) == set(b.matches)
    for mid, m in a.matches.items():
        other = b.matches[mid]
        assert (m.seed, m.input_context, m.effective_health) == (
            other.seed, other.input_context, other.effective_health
        )
        assert m.log_anchor_hash != other.log_anchor_hash
        assert score(m.result) == score(other.result) and points(m.result) == points(other.result)
    return trace


def replay_kernel(side, source):
    event = side.advance
    # Pure counterfactual only. Never pass this projection to Save, Tour or match execution.
    view = SimpleNamespace(week=event.completed_week, players=event.completed_players, fingerprint=source)
    world = SimpleNamespace(players=side.life.players, lifecycle_policy=side.life.policy)
    return develop_and_recover(
        view, world, completed_week=event.completed_week, seed=event.seed,
        policy=event.policy, counts=event.played_counts, official=True,
    )


def rolls(event, player, name, sources):
    policy = event.policy
    width = event.completed_week.calendar.weeks_per_year
    modulus = 10000 * width
    rate = policy.annual_change_basis_points + (
        player.current_form - player.long_term_form_norm
    ) * policy.annual_form_influence_basis_points
    remainder = max(0, rate) % modulus
    results = []
    for source in sources:
        args = (policy.policy_id, source, event.seed, player.player_id, name)
        message = "|".join(map(str, args)).encode()
        roll = int.from_bytes(blake2b(message, digest_size=8).digest(), "big") % modulus
        assert roll == _roll(*args, modulus=modulus)
        results.append(roll)
    assert (results[0] < remainder) != (results[1] < remainder)
    return dict(attribute=name, threshold=remainder, modulus=modulus, rolls=results)


def development(a, b):
    x, y = a.advance, b.advance
    assert x.completed_players == y.completed_players and len(x.completed_players) == 1000
    assert (x.seed, x.policy, x.completed_week, x.played_counts) == (
        y.seed, y.policy, y.completed_week, y.played_counts
    )
    assert x.source_lifecycle_fingerprint == y.source_lifecycle_fingerprint
    expected = [side.advance.target_players_fingerprint for side in (a, b)]
    assert expected == [
        "dabf4b81d1cddaf2b83c70c924d9610522a2cf4a056ce9dd327a5c7d2f3af944",
        "4deb0dfefe85335fc60f6c21ffaccbe94de3d9bf1505bf139727a91f519f5e96",
    ]
    for inputs in (a, b):
        for target in (a, b):
            assert replay_kernel(inputs, target.source) == (
                target.advance.developed_players, target.advance.recovered_players
            )
    changes, players, witness = 0, 0, None
    for before, left, right in zip(x.completed_players, x.developed_players, y.developed_players, strict=True):
        assert left.player_id == right.player_id == before.player_id
        if left.attributes == right.attributes:
            continue
        players += 1
        for (attr, n), (other, m) in zip(left.attributes, right.attributes, strict=True):
            assert attr == other
            if n != m:
                proof = rolls(x, before, attr, (a.source, b.source))
                changes += 1
                witness = witness or dict(proof, before=dict(before.attributes)[attr], after=[n, m])
    assert changes >= players > 0
    return dict(pre=records_fingerprint(x.completed_players), post=expected,
                kernel_comparisons=4, players=players, changed_attributes=changes, example=witness)


def score(result):
    return result.model_dump(mode="json", exclude={"rally_log", "timeline_log", "stamina_log"})


def points(result):
    return [(e.set_number, e.winner_player_id, e.score_after.points_a, e.score_after.points_b)
            for e in result.rally_log.events]


def cross_check(m, other):
    # Hold the anchor, health and seed fixed. Only replace MatchContext.
    def rerun(context):
        return MatchEngine(DeterministicRng(m.seed)).simulate(
            context, log_anchor_hash=m.log_anchor_hash, effective_match_health=m.effective_health,
        )

    for actual in (m, other):
        repeated = rerun(actual.input_context)
        assert score(repeated) == score(actual.result)
        assert points(repeated) == points(actual.result)
    assert m.input_context != other.input_context
    changed = []
    for left, right in zip(m.canonical_projections, other.canonical_projections, strict=True):
        after = dict(right.legacy_engine_values)
        changed.append({k: [v, after[k]] for k, v in left.legacy_engine_values if v != after[k]})
    return dict(match=canonical_hash(m.match_id), seed=m.seed, projected_deltas=changed,
                scores=[[(s.winner_player_id == r.player_a_id, s.winner_games, s.loser_games)
                         for s in r.sets] for r in (m.result, other.result)],
                rallies=[len(points(r)) for r in (m.result, other.result)],
                winner_changed=m.result.winner_player_id != other.result.winner_player_id,
                same_anchor_replays=2)


def compare(a, b):
    assert a.head == b.head and a.root != b.root
    comparable, contexts, different_points, different_scores = 0, 0, 0, 0
    witness = None
    for mid, m in a.matches.items():
        other = b.matches.get(mid)
        if other is None or m.seed != other.seed or m.effective_health != other.effective_health:
            continue
        if (m.result.player_a_id, m.result.player_b_id) != (other.result.player_a_id, other.result.player_b_id):
            continue
        comparable += 1
        contexts += int(m.input_context != other.input_context)
        different_points += int(points(m.result) != points(other.result))
        if score(m.result) != score(other.result):
            different_scores += 1
            if witness is None:
                witness = cross_check(m, other)
    return dict(head=a.head, roots=[a.root, b.root], matches=[len(a.matches), len(b.matches)],
                comparable=comparable, different_contexts=contexts, different_points=different_points,
                different_scores=different_scores, rallies=[a.rallies, b.rallies], score_witness=witness)
