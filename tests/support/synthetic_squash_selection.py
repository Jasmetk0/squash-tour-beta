"""Selection preview for the synthetic Setup pilot. No production API extensions."""

from dataclasses import dataclass

from beta_engine.domain.run_packages import canonical_hash
from tests.support.synthetic_squash_calendar import calendar_impact, require_compatible, reschedule
from tests.support.synthetic_squash_packages import HOST, PLAN, POINTS, RULES
from tests.support.synthetic_squash_season import (
    BRANCH, PACKAGES, get, package_confirmation, post, saved_packages,
)
from tests.support.synthetic_squash_updates import EARLY, LABEL, SPRING, _save


@dataclass(frozen=True)
class Selection:
    entities: tuple[str, ...]
    points_choice: str | None = None

    def resolutions(self, conflicts):
        required = LABEL in self.entities and LABEL + ":local_divergence" in conflicts
        if required:
            if self.points_choice not in ("keep_run", "use_source"):
                raise ValueError("Choose keep_run or use_source for the local points table")
            return {LABEL: self.points_choice}
        if self.points_choice is not None:
            raise ValueError("Unexpected points decision")
        return {}


@dataclass(frozen=True)
class Review:
    preview: dict
    impact: dict

    @property
    def fingerprint(self):
        return canonical_hash({
            "package_preview": self.preview["preview_fingerprint"], "impact": self.impact,
        })


def _label(item):
    return f"{item.source_package_id}/{item.source_entity_id}"


def _validate_scope(preview, available, selected):
    keys = set(selected)
    if len(keys) != len(selected) or not keys.issubset(available):
        raise ValueError("Unknown or duplicate package selection")
    if keys.intersection(preview["invalid"]):
        raise ValueError("Invalid selected entity")
    _validate_conflicts(preview, keys)


def _validate_conflicts(preview, selected):
    packages = {key.split("/")[0] for key in selected}
    packages.add(preview["document"]["package_id"])
    for problem in preview["conflicts"]:
        if _blocks_selection(problem, selected, packages):
            raise ValueError(f"Incompatible selection: {problem}")


def _blocks_selection(problem, selected, packages):
    if problem == LABEL + ":local_divergence":
        return False  # Selection.resolutions handles this fixture's manual edit.
    if problem.endswith(":incompatible_reference"):
        ends = problem.removesuffix(":incompatible_reference").split("->")
        return not selected.isdisjoint(ends)
    return problem.split("@")[0].split(":")[0] in packages


def _offered_entities(source):
    return {
        f"{leaf.package_id}/{item.source_entity_id}": item
        for leaf in source.leaf_documents() for item in leaf.entities
    }


def _overlay(source, choice, preview, current):
    offered = _offered_entities(source)
    selected = choice.entities
    _validate_scope(preview, set(offered), selected)
    resolutions = choice.resolutions(preview["conflicts"])
    accepted = {k: offered[k] for k in selected if resolutions.get(k) != "keep_run"}
    impact = {
        "selected": sorted(selected), "excluded": sorted(set(offered) - set(selected)),
        "decisions": resolutions, "from_source": sorted(accepted),
    }
    return {**current, **accepted}, impact


def _is_resolved(index, owner, ref):
    key = _label(ref)
    target = index.get(key)
    if target is None:
        return False
    if target.entity_kind != ref.expected_entity_kind:
        raise ValueError(f"{owner}->{key}: wrong kind")
    if target.entity_schema_version < ref.minimum_schema_version:
        raise ValueError(f"{owner}->{key}: wrong schema")
    return True


@dataclass(frozen=True)
class Dependencies:
    links: frozenset[str]
    missing: frozenset[str]

    def changes_from(self, previous):
        return {
            "unresolved": sorted(self.missing),
            "resolved": sorted(self.links & previous.missing),
            "links": sorted(self.links),
        }


def _dependencies(index):
    links, missing = set(), set()
    for owner, item in index.items():
        for ref in item.references:
            group = links if _is_resolved(index, owner, ref) else missing
            group.add(f"{owner}->{_label(ref)}")
    return Dependencies(frozenset(links), frozenset(missing))


def _targets(item):
    return {_label(ref) for ref in item.references}


def _missing_for_plan(index, key):
    pending, visited, missing = {key}, set(), set()
    while pending:
        owner = pending.pop()
        visited.add(owner)
        targets = _targets(index[owner])
        pending.update(targets.intersection(index) - visited)
        missing.update(f"{owner}->{k}" for k in targets.difference(index))
    return sorted(missing)


def _plan_effect(index, key, registered):
    plan = index[key]
    required = (LABEL, POINTS.reference.expected_entity_kind)
    if required not in {(_label(r), r.expected_entity_kind) for r in plan.references}:
        raise ValueError(f"Unrecognized synthetic points reference in {key}")
    missing = _missing_for_plan(index, key)
    return {
        "missing": missing,
        "proposal": None if missing else index[LABEL].payload["point_table"],
        "registered": registered.get(plan.source_entity_id),
    }


def _impact(current, effective, registered):
    changes = _dependencies(effective).changes_from(_dependencies(current))
    return {
        **changes,
        "plans": {
            key: _plan_effect(effective, key, registered)
            for key, item in effective.items()
            if item.entity_kind == PLAN.reference.expected_entity_kind
        },
        "points_before": current[LABEL].payload,
        "points_after": effective[LABEL].payload,
    }


def _registered_tables(server, head):
    # Only signed editions are authoritative for an already materialized event.
    repo = server.app.state.runtime.repository
    saved = repo.get_branch_saved_revision(revision_id=head)
    tour = saved.payload["content"].get("calendar_tour_authority")
    if tour is None:
        return {}
    editions = [a["edition"] for a in tour["state"]["editions"]]
    return {e["edition_id"]: e["point_table"] for e in editions}


def preview_selection(server, source, choice):
    preview = post(server.base_url + PACKAGES + "/preview", {
        "document": source.model_dump(mode="json"),
    }, 200)
    head = preview["saved_head_revision_id"]
    state = saved_packages(server, head)
    if state.fingerprint != preview["current_state_fingerprint"]:
        raise ValueError("Saved package changed during review")
    current = {_label(e): e for e in state.entities}
    effective, selection = _overlay(source, choice, preview, current)
    details = _impact(current, effective, _registered_tables(server, head))
    dates = calendar_impact(server, source, selection["from_source"])
    return Review(preview, {**selection, **details, "dates": dates})


def confirm_selection(server, source, choice, expected_fingerprint):
    # Rebuild the exact selection. The HTTP application still does its own
    # transactional head, draft, source and preview checks at Confirm.
    fresh = preview_selection(server, source, choice)
    if fresh.fingerprint != expected_fingerprint:
        raise ValueError("Selection preview is stale")
    if not fresh.impact["selected"]:
        raise ValueError("Empty selection has nothing to save")
    require_compatible(fresh.impact["dates"])
    return _apply_review(server, fresh)


def _apply_review(server, fresh):
    preview = fresh.preview
    request = package_confirmation(
        {"document": preview["document"]}, preview, "sample-" + fresh.fingerprint,
    )
    applied = post(server.base_url + PACKAGES + "/confirm", {
        **request, "selected_entities": fresh.impact["selected"],
        "conflict_resolutions": fresh.impact["decisions"],
    }, 200)
    index = get(server.base_url + BRANCH + "/saved-revisions")
    head = index["saved_head_revision_id"]
    assert head == preview["saved_head_revision_id"]
    if not applied["already_applied"]:
        head = _save(server, applied["draft_version"])
    state = saved_packages(server, head)
    assert state.fingerprint == applied["state_fingerprint"]
    return head, state


def _check_spring_links(plan):
    expected = (SPRING.reference, RULES.reference, POINTS.reference, HOST)
    if len(plan.references) != len(expected) or not all(r in plan.references for r in expected):
        raise ValueError("Expected the complete set of spring references")


def _correction(server, source, dates):
    proposal = reschedule(server, source, dates, EARLY)
    _check_spring_links(proposal.entities[0])
    key = f"{EARLY.package}/{EARLY.key}"
    choice = Selection((key,))
    review = preview_selection(server, proposal, choice)
    effect = review.impact["plans"][key]
    if effect["missing"]:
        raise ValueError(f"Unresolved schedule dependencies: {effect['missing']}")
    if effect["registered"] is not None or key not in review.preview["additions"]:
        raise ValueError("A corrected copy needs an unused destination")
    return proposal, choice, review


def review_correction(server, source, dates):
    return _correction(server, source, dates)[2]


def confirm_correction(server, source, dates, expected_fingerprint):
    proposal, choice, fresh = _correction(server, source, dates)
    if fresh.fingerprint != expected_fingerprint:
        raise ValueError("Calendar review is stale")
    return confirm_selection(server, proposal, choice, expected_fingerprint)
