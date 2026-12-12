"""Persist alternative calculations as a partial package, outside the live Tour."""

from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, PackageEntity, PackageType, SourceReference, canonical_hash,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from tests.support.synthetic_squash_awards import SUPPLEMENT
from tests.support.synthetic_squash_entry import saved_inputs
from tests.support.synthetic_squash_plan import (
    KIND, PACKAGE, _check_preview, _successor, plan_from_history, read_plan, saved_history,
)
from tests.support.synthetic_squash_rehearsal import trial_series
from tests.support.synthetic_squash_slots import EVENT, SCOPE
from tests.support.synthetic_squash_timing import position
from tests.support.synthetic_squash_transfer import DESTINATION, recover_leaf
from tests.support.synthetic_squash_updates import EARLY


PROJECTION = "sample_spring_w9_review"
PURPOSE = "synthetic-projection-only"


def _next_field(snapshot, applications, plan):
    authority = TournamentRankingSnapshotAuthority(
        **SCOPE, event_id="sample-next-cut", schema_version="tournament_ranking_snapshot_authority.v2",
        ranking_week=position(plan.ranking.ranking_week.calendar, 9), ranking_snapshot=snapshot,
        adopted_by_command_id="synthetic-w9-comparison",
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=authority, applications=applications, capacity=plan.field.capacity,
    )
    order = tuple(r.player_id for r in snapshot.rows)
    assert field.direct_main_player_ids == order[:3]
    assert field.qualification_player_ids == order[3:5]
    assert field.below_qualification_cut_player_ids == order[5:]
    return field


def review_fields(review, plan):
    # All six apply for Main in one hypothetical slot. Only the ranking input changes.
    applications = tuple(
        TournamentEntryApplication(
            **SCOPE, event_id="sample-next-cut", player_id=row.player_id,
            application_id="next-" + row.player_id, entry_window="main",
            decision_slot_ordinal=1, nr_tie_break_token="test-" + row.player_id,
        )
        for row in review.control.rows
    )
    prior = _next_field(review.control, applications, plan)
    after = _next_field(review.candidate, applications, plan)
    return prior, after


def _case(stream, trial):
    plan, _, played, terminal, review = trial
    prior, after = review_fields(review, plan)
    return {
        "stream": stream,
        "seeds": {key: str(game.seed) for key, game in played.items()},
        "rallies": sum(len(g.result.rally_log.events) for g in played.values()),
        "terminal": terminal.fingerprint, "matches": review.result.model_dump(mode="json"),
        "points": [row.model_dump(mode="json") for row in review.rows],
        "ranking": review.candidate.model_dump(mode="json"),
        "selection": after.model_dump(mode="json"),
        "ranking_hash": review.candidate.fingerprint,
        "cuts": [prior.fingerprint, after.fingerprint],
    }


def projection_proof(cases):
    if [case["stream"] for case in cases] != list(range(8)):
        raise ValueError("Expected the complete ordered set of eight variations")
    return canonical_hash([(c["terminal"], c["ranking_hash"], c["cuts"]) for c in cases])


def _payload(trials):
    cases = []
    control = None
    for stream, trial in enumerate(trials):
        review = trial[-1]
        if control is not None and review.control != control:
            raise ValueError("All trials require the same control")
        control = review.control
        cases.append(_case(stream, trial))
    return {
        "proof": projection_proof(cases), "cases": cases,
        "control": control.model_dump(mode="json"),
    }


def _document(plan, source, trials):
    head, (packages, tour, life) = source
    brackets = SourceReference(
        source_package_id=PACKAGE, source_entity_id=plan.documents[-1].entities[0].source_entity_id,
        expected_entity_kind=KIND,
    )
    item = PackageEntity(
        source_entity_id="review-w9", entity_kind="sample.calendar.projection.v1",
        scope=PURPOSE, references=(EARLY.reference, brackets, SUPPLEMENT.reference),
        payload=_payload(trials),
    )
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR, package_id=PROJECTION, source_version=1,
        explicit_scope=(PURPOSE,), entities=(item,), provenance={
            **EVENT, "synthetic": True, "purpose": PURPOSE, "source_revision": head,
            "package_state": packages.fingerprint, "tour": tour.fingerprint,
            "checkpoint": tour.checkpoint_fingerprint, "roster": life.fingerprint,
            "brackets": plan.parent, "position": tour.week.model_dump(mode="json"),
        },
    )


def preview_projection(server):
    reviewed = read_plan(server)
    plan, source = reviewed
    trials = trial_series(server, reviewed, active_head=source[0], reverse=False)
    doc = _document(plan, source, trials)
    preview = DESTINATION.review(server, doc)
    _check_preview(preview, source, doc)
    if preview["document"] != doc.model_dump(mode="json"):
        raise ValueError("Preview changed the proposed document")
    return preview, doc


def verify_projection(stored, regenerated):
    if stored.source_fingerprint != regenerated.source_fingerprint:
        raise ValueError("Projection differs from the independent replay")


def restore_projection(server):
    history = saved_history(server)
    head = history[-1]["revision_id"]
    current = saved_inputs(server, head)
    stored = recover_leaf(current[0], PROJECTION, 1)
    # Choose the parent from branch history. Never follow a revision claimed by the item.
    reviewed = plan_from_history(server, history[:-1])
    plan, source = reviewed
    if stored.provenance["source_revision"] != source[0]:
        raise ValueError("Projection requires its direct Saved parent")
    _successor(source[1], current, stored)
    trials = trial_series(server, reviewed, active_head=head, reverse=True)
    regenerated = _document(plan, source, trials)
    verify_projection(stored, regenerated)
    return stored, regenerated, plan.ranking
