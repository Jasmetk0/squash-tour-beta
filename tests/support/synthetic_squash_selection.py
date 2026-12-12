"""Selection preview for the synthetic Setup pilot. No production API extensions."""

from dataclasses import dataclass

from beta_engine.domain.run_packages import canonical_hash
from tests.support.synthetic_squash_packages import PLAN, POINTS
from tests.support.synthetic_squash_season import (
    BRANCH, PACKAGES, get, package_confirmation, post, saved_packages,
)
from tests.support.synthetic_squash_updates import LABEL, _save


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
    if len(set(selected)) != len(selected) or set(selected) - available:
        raise ValueError("Unknown or duplicate package selection")
    if set(selected).intersection(preview["invalid"]):
        raise ValueError("Invalid selected entity")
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
        return bool(set(selected).intersection(ends))
    return problem.split("@")[0].split(":")[0] in packages


def _overlay(source, choice, preview, current):
    offered = {
        f"{leaf.package_id}/{item.source_entity_id}": item
        for leaf in source.leaf_documents() for item in leaf.entities
    }
    selected = choice.entities
    _validate_scope(preview, set(offered), selected)
    resolutions = choice.resolutions(preview["conflicts"])
    accepted = {k: offered[k] for k in selected if resolutions.get(k) != "keep_run"}
    impact = {
        "selected": sorted(selected), "excluded": sorted(set(offered) - set(selected)),
        "decisions": resolutions, "from_source": sorted(accepted),
    }
    return {**current, **accepted}, impact


def _status(target, ref):
    if target is None:
        return "unresolved"
    if target.entity_kind != ref.expected_entity_kind:
        return "wrong kind"
    if target.entity_schema_version < ref.minimum_schema_version:
        return "wrong schema"
    return "resolved"


def _edges(index):
    return {
        f"{key}->{_label(ref)}": _status(index.get(_label(ref)), ref)
        for key, item in index.items() for ref in item.references
    }


def _missing_for_plan(index, key):
    pending, visited, missing = [key], set(), set()
    while pending:
        owner = pending.pop()
        if owner in visited:
            continue
        visited.add(owner)
        for ref in index[owner].references:
            target = _label(ref)
            if target in index:
                pending.append(target)
            else:
                missing.add(f"{owner}->{target}")
    return sorted(missing)


def _plan_effects(index, registered):
    effects = {}
    for key, plan in index.items():
        if plan.entity_kind != PLAN.reference.expected_entity_kind:
            continue
        required = (LABEL, POINTS.reference.expected_entity_kind)
        if required not in {(_label(r), r.expected_entity_kind) for r in plan.references}:
            raise ValueError(f"Unrecognized synthetic points reference in {key}")
        missing = _missing_for_plan(index, key)
        effects[key] = {
            "missing": missing,
            "proposal": None if missing else index[LABEL].payload["point_table"],
            "registered": registered.get(plan.source_entity_id),
        }
    return effects


def _checked_edges(effective):
    after = _edges(effective)
    bad = {k: v for k, v in after.items() if v not in ("resolved", "unresolved")}
    if bad:
        raise ValueError(f"Incompatible selected dependencies: {bad}")
    return after


def _impact(current, effective, registered):
    before, after = _edges(current), _checked_edges(effective)
    links = sorted(k for k, v in after.items() if v == "resolved")
    return {
        "unresolved": sorted(k for k, v in after.items() if v == "unresolved"),
        "resolved": [k for k in links if before.get(k) == "unresolved"],
        "links": links,
        "plans": _plan_effects(effective, registered),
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
    return Review(preview, {**selection, **details})


def confirm_selection(server, source, choice, expected_fingerprint):
    # Rebuild the exact selection. The HTTP application still does its own
    # transactional head, draft, source and preview checks at Confirm.
    fresh = preview_selection(server, source, choice)
    if fresh.fingerprint != expected_fingerprint:
        raise ValueError("Selection preview is stale")
    if not fresh.impact["selected"]:
        raise ValueError("Empty selection has nothing to save")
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
