"""An internal partial Calendar plan for one synthetic Edition, never live Entry state."""

import json
from dataclasses import dataclass

from beta_engine.application.calendar_package_run_adapter import (
    CALENDAR_EVENT_ENTITY_KIND, CalendarPackageRunAdapter,
)
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, PackageEntity, PackageType, SourceReference,
)
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionBatchAuthority,
)
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryField, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from tests.api.test_calendar_tour_flow import inspect
from tests.support.synthetic_squash_entry import (
    EVENT, Proposal, _check_closing, _proposal_batch, bind_at_publication, capacity_for,
    draw_proposal, exact_publication, saved_inputs, saved_schedule,
)
from tests.support.synthetic_squash_season import history_rows
from tests.support.synthetic_squash_slots import field_rows
from tests.support.synthetic_squash_transfer import DESTINATION, recover_leaf
from tests.support.synthetic_squash_updates import EARLY


PACKAGE = "sample_spring_review"
KIND = "sample.calendar.entry_proposal.v2"
SCOPE = "synthetic-entry-planning"
WEEKS = (4, 5, 6, 7)


@dataclass(frozen=True)
class Plan:
    documents: tuple[CanonicalPackageDocument, ...] = ()
    batches: tuple[TournamentApplicationSubmissionBatchAuthority, ...] = ()
    ranking: TournamentRankingSnapshotAuthority | None = None
    field: TournamentEntryField | None = None

    @property
    def rows(self):
        if not self.batches:
            return ()
        return field_rows(self.batches, self.batches[0].submission_week.calendar)

    @property
    def parent(self):
        return self.documents[-1].source_fingerprint if self.documents else None


def require_next_week(count, week):
    if count >= len(WEEKS):
        raise ValueError("This Edition already has both proposed draws")
    if (week.season_index, week.week) != (0, WEEKS[count]):
        raise ValueError("Expected the next synthetic plan week in season one")


def _source_link(week):
    season = week.calendar.label(week.season_index)
    return SourceReference(
        source_package_id=CalendarPackageRunAdapter.package_id_for_season(season),
        source_entity_id=EARLY.key, expected_entity_kind=CALENDAR_EVENT_ENTITY_KIND,
    )


def _document(plan, head, inputs, payload):
    packages, tour, _ = inputs
    item = PackageEntity(
        source_entity_id=f"review-w{tour.week.week}", entity_kind=KIND, scope=SCOPE,
        references=(EARLY.reference, _source_link(tour.week)), payload=payload,
    )
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR, package_id=PACKAGE,
        source_version=len(plan.documents) + 1, parent_source_fingerprint=plan.parent,
        explicit_scope=(SCOPE,), entities=(item,),
        provenance={
            **EVENT, "synthetic": True, "purpose": "proposal_only",
            "source_revision": head, "package_state": packages.fingerprint,
            "tour": tour.fingerprint, "position": tour.week.model_dump(mode="json"),
        },
    )


def _ranking(inputs, previous, dates):
    tour = inputs[1]
    published = dates["ranking_publication_week"]
    if tour.week.ordinal < published.ordinal:
        return None
    if tour.week == published:
        return bind_at_publication(inputs)
    if previous != exact_publication(tour.rankings, published):
        raise ValueError("The W5 publication changed")
    return previous


def _selection(plan, inputs, request):
    seen = {row.player_id for row in plan.rows}
    if seen.intersection(request.players):
        raise ValueError("Player already proposed for this Edition")
    batch = _proposal_batch(inputs, request)
    return (*plan.batches, batch), {"batch": batch.model_dump(mode="json")}


def _brackets(server, plan, inputs):
    _check_closing(inputs, plan.ranking)
    field = TournamentEntryFieldResolver.build_initial(
        authority=plan.ranking, applications=plan.rows, capacity=capacity_for(server, inputs[0]),
    )
    ticket, draw = draw_proposal(plan.ranking, field)
    return field, {
        "field": field.model_dump(mode="json"), "draw_input": ticket.model_dump(mode="json"),
        "brackets": draw.model_dump(mode="json"),
    }


def _next_plan(server, plan, source, players):
    head, inputs = source
    packages, tour, _ = inputs
    require_next_week(len(plan.documents), tour.week)
    dates = saved_schedule(packages, tour)
    ranking = _ranking(inputs, plan.ranking, dates)
    if tour.week.week == WEEKS[-1]:
        if players:
            raise ValueError("Draw week does not accept selections")
        field, payload = _brackets(server, plan, inputs)
        batches = plan.batches
    else:
        request = Proposal(head, entry_window_at(dates, tour.week), tuple(sorted(players)))
        batches, payload = _selection(plan, inputs, request)
        field = None
    _link_publication(payload, ranking, tour.week)
    doc = _document(plan, head, inputs, payload)
    return Plan((*plan.documents, doc), batches, ranking, field)


def _link_publication(payload, ranking, week):
    if ranking is None:
        return
    if ranking.ranking_week == week:
        payload["ranking_binding"] = ranking.model_dump(mode="json")
    else:
        payload["binding_fingerprint"] = ranking.fingerprint


def _versions(packages):
    return tuple(v for v in packages.package_versions if v.package_id == PACKAGE)


def _members(packages):
    return tuple(e for e in packages.entities if e.source_package_id == PACKAGE)


def _check_new_item(old, new, doc):
    item, = doc.entities
    if len(new.entities) != len(old.entities) + 1 or new.entities[:-1] != old.entities:
        raise ValueError("Expected one addition with all older entities intact")
    added = new.entities[-1]
    actual = added.source_package_id, added.source_package_version, added.source_entity_id
    if actual != (doc.package_id, doc.source_version, item.source_entity_id):
        raise ValueError("Unexpected source for the new item")


def _other_versions(packages, key):
    return tuple(v for v in packages.package_versions if (v.package_id, v.source_version) != key)


def _check_delta(old, new, doc):
    _check_new_item(old, new, doc)
    key = doc.package_id, doc.source_version
    if old.package_versions != _other_versions(new, key):
        raise ValueError("Earlier package versions changed")
    if recover_leaf(new, *key) != doc:
        raise ValueError("The direct successor does not hold this plan version")


def _successor(inputs, saved, doc):
    packages, tour, _ = inputs
    after, owner, _ = saved
    if owner.fingerprint != tour.fingerprint:
        raise ValueError("A proposal must leave Tour unchanged")
    _check_delta(packages, after, doc)
    return after.fingerprint


def _check_step(plan, before, previous):
    if len(_versions(before)) != len(plan.documents):
        raise ValueError("The source already includes a different proposal history")
    if previous is not None and before.fingerprint != previous:
        raise ValueError("Other packages changed between reviews")


def _selections(payload):
    if "batch" not in payload:
        return ()
    batch = TournamentApplicationSubmissionBatchAuthority.model_validate_json(
        json.dumps(payload["batch"])
    )
    return tuple(s.player_id for s in batch.submissions)


def _replay_one(server, plan, doc, inputs):
    item, = doc.entities
    head = doc.provenance["source_revision"]
    rebuilt = _next_plan(server, plan, (head, inputs), _selections(item.payload))
    if rebuilt.parent != doc.source_fingerprint:
        raise ValueError("Plan differs from the original Saved inputs")
    return rebuilt


def _ordered_documents(packages):
    versions = _versions(packages)
    expected = tuple(range(1, len(versions) + 1))
    if tuple(v.source_version for v in versions) != expected:
        raise ValueError("Proposal versions must be consecutive")
    if len(_members(packages)) != len(versions):
        raise ValueError("Expected one partial proposal per week")
    return tuple(recover_leaf(packages, PACKAGE, version) for version in expected)


def _reconstruct(server, packages, edges):
    plan = Plan()
    previous = None
    for doc in _ordered_documents(packages):
        source = doc.provenance["source_revision"]
        if source not in edges:
            raise ValueError("Proposal has no direct successor in this history")
        inputs = saved_inputs(server, source)
        _check_step(plan, inputs[0], previous)
        plan = _replay_one(server, plan, doc, inputs)
        previous = _successor(inputs, saved_inputs(server, edges[source]), doc)
    _check_step(plan, packages, previous)
    return plan


def saved_history(server):
    view = inspect(server)
    if not view["saved"] or not view["state"]:
        raise ValueError("Expected a Saved native Tour")
    return history_rows(server, view["saved_head_revision_id"])


def plan_from_history(server, rows):
    head = rows[-1]["revision_id"]
    edges = {row["parent_revision_id"]: row["revision_id"] for row in rows[1:]}
    current = saved_inputs(server, head)
    plan = _reconstruct(server, current[0], edges)
    if plan.field is not None:
        _check_closing(current, plan.ranking)
    return plan, (head, current)


def read_plan(server):
    return plan_from_history(server, saved_history(server))


def _check_preview(result, source, document):
    if (result["saved_head_revision_id"], result["current_state_fingerprint"]) != (
        source[0], source[1][0].fingerprint,
    ):
        raise ValueError("Proposal source changed before Preview")
    if any(result[key] for key in ("invalid", "conflicts", "updates", "unchanged", "unresolved")):
        raise ValueError("Only one fully linked proposal may be added")
    if result["additions"] != [f"{document.package_id}/{document.entities[0].source_entity_id}"]:
        raise ValueError("Unexpected proposal selection")


def preview_plan(server, players):
    plan, source = read_plan(server)
    staged = _next_plan(server, plan, source, players)
    document = staged.documents[-1]
    result = DESTINATION.review(server, document)
    _check_preview(result, source, document)
    return result
