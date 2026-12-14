"""Two disposable, independently created FAX Runs and a real Saved-branch boundary.

Only production v5 rules can write. The candidate runs purely on detached inputs.
"""

from contextlib import TemporaryDirectory
from dataclasses import replace
from itertools import count
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server
from tests.support.fax_reference import copy_reference_source, compute_source_tree_hash, fax_opening_plan

from beta_engine.api.deps import get_pre_alpha_fax_reference_materialization_service
from beta_engine.application.calendar_initial_world import initial_turn_pro_evidence
from beta_engine.application.fax_preseason import PreseasonSource, preseason_decisions
from beta_engine.application.native_calendar_cohort_service import build_native_calendar_cohort
from beta_engine.application.pre_alpha_fax_reference_materialization import (
    PreAlphaFaxReferenceMaterializeCommand, PreAlphaFaxReferenceRequest,
)
from beta_engine.application.run_branch_creation_service import RunBranchCreationService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tools.phase5_seed_contract import Scenario, digest, model

OUT = Path("phase5-openings.json")


def factory(label):
    sequence = count()

    def identifier(kind):
        key = f"squash-tour-beta/diagnostic/phase5/{label}/{kind}/{next(sequence)}"
        return f"{kind}-" + uuid5(NAMESPACE_URL, key).hex

    return identifier


def create(server, source, label):
    injected = get_pre_alpha_fax_reference_materialization_service(SimpleNamespace(app=server.app))
    service = replace(injected, id_factory=factory(label))
    request = PreAlphaFaxReferenceRequest(
        display_name=f"Seed comparison {label}", world_package_id=source.world_id,
        seed=200001, target_pool_size=1000, opening_mode="native_v87.v1", opening_plan=fax_opening_plan(),
    )
    preview = service.preview(request)
    assert preview.ready_to_materialize
    result = service.materialize(PreAlphaFaxReferenceMaterializeCommand(
        request=request, expected_preview_fingerprint=preview.preview_fingerprint,
    ))
    assert result.player_count == 1000
    return load(service.repository, result.run_id, result.branch_id, result.saved_revision_id)


def load(repo, run, branch, expected):
    scope = dict(run_id=run, branch_id=branch)
    saved = repo.get_branch_revision_state(branch_id=branch).saved_revision
    assert (saved.run_id, saved.branch_id, saved.revision_id) == (run, branch, expected)
    world = load_saved_initial_world(saved.payload, **scope)
    packages = load_saved_run_package_state(saved.payload, **scope)
    countries = WorldPackageRunAdapter.project_countries(packages, package_id=world.world_package_id)
    return SimpleNamespace(saved=saved, world=world, countries=countries)


def opening(side, candidate):
    world = side.world
    evidence = world.initial_turn_pro
    scenario = Scenario(world.bootstrap_seed, world.bootstrap_seed)
    assert evidence.schema_version == "initial_turn_pro.v3"
    run = scenario.address("perception") if candidate else world.run_id
    branch = scenario.address("continuation") if candidate else evidence.history_branch_id
    policy = PlayerSportingBootstrapPolicy.model_validate(evidence.sporting_bootstrap_policy)
    decisions = preseason_decisions(
        PreseasonSource(run, branch, world.run_calendar, world.bootstrap_seed),
        players=world.players, model=evidence.model, bootstrap=policy,
    )
    regenerated = initial_turn_pro_evidence(
        run_id=run, run_calendar=world.run_calendar, players=world.players,
        model=evidence.model, seed=world.bootstrap_seed, history_branch_id=branch,
        sporting_bootstrap_policy=evidence.sporting_bootstrap_policy,
    )
    assert regenerated.professional_player_ids == tuple(d.player_id for d in decisions)
    if not candidate:
        assert regenerated == evidence
    return {d.player_id: d.effective_week.ordinal for d in decisions}


def cohort(side, candidate):
    world = side.world
    scenario = Scenario(world.bootstrap_seed, world.bootstrap_seed)
    return build_native_calendar_cohort(
        clock=world.run_calendar, season_index=0, world_id=world.world_package_id,
        run_id=scenario.address("arrival") if candidate else world.run_id,
        countries=list(side.countries.countries), country_content_fingerprint=side.countries.content_fingerprint,
        base_annual_intake_target=200,
    )


def facts(side):
    policy = PlayerSportingBootstrapPolicy.model_validate(side.world.initial_turn_pro.sporting_bootstrap_policy)
    return digest([{
        "generated": p.model_dump(mode="json", exclude={"bootstrap_id", "bootstrap_fingerprint"}),
        "sport": model(derive_bootstrap_record(p, policy)),
    } for p in side.world.players])


def comparison(a, b):
    assert a.saved.run_id != b.saved.run_id and a.saved.branch_id != b.saved.branch_id
    assert a.world.fingerprint != b.world.fingerprint and a.world.bootstrap_seed == b.world.bootstrap_seed
    assert a.countries.content_fingerprint == b.countries.content_fingerprint
    factual = facts(a)
    assert factual == facts(b)
    old = [opening(s, False) for s in (a, b)]
    new = [opening(s, True) for s in (a, b)]
    assert old[0] != old[1] and new[0] == new[1]
    result = dict(
        saved_ids=[s.saved.revision_id for s in (a, b)], distinct_world_hashes=True,
        seed=a.world.bootstrap_seed, opening_players=len(a.world.players),
        common_player_facts=factual, original_professionals=list(map(len, old)),
        original_different_membership=len(set(old[0]) ^ set(old[1])),
        original_different_dates_common_members=sum(
            old[0][p] != old[1][p] for p in old[0].keys() & old[1].keys()
        ),
        isolated_professionals=list(map(len, new)), isolated_member_dates=digest(new[0]),
    )
    print("OPENING", json.dumps(result), flush=True)
    before = [cohort(s, False) for s in (a, b)]
    candidate = [cohort(s, True) for s in (a, b)]
    assert before[0].content_fingerprint != before[1].content_fingerprint
    assert candidate[0].records == candidate[1].records
    assert candidate[0].content_fingerprint == candidate[1].content_fingerprint
    result.update(
        original_cohort_totals=[c.annual_target for c in before],
        original_different_weeks=sum(x != y for x, y in zip(*(s.week_counts for s in before), strict=True)),
        isolated_cohort_totals=[c.annual_target for c in candidate],
        isolated_equal_records=candidate[0].content_fingerprint,
    )
    return result


def reviewed_fork(repo, parent):
    command = RunBranchCreationService(repo, factory("fork"))
    source = parent.saved
    scope = dict(run_id=source.run_id, source_branch_id=source.branch_id,
                 source_saved_revision_id=source.revision_id, display_name="Inherited seed")
    preview = command.preview(**scope)
    assert preview["can_create"], preview["blockers"]
    review = dict(expected_preview_fingerprint=preview["preview_fingerprint"],
                  explicit_confirmation=True, command_id="phase5-reviewed-fork")
    result = command.create_from_saved_revision(**scope, review=review)
    assert result == command.create_from_saved_revision(**scope, review=review)
    fork = load(repo, source.run_id, result.branch_id, result.saved_head_revision_id)
    assert fork.saved.parent_revision_id == source.revision_id
    assert fork.world.initial_turn_pro == parent.world.initial_turn_pro
    assert fork.world.initial_turn_pro.history_branch_id == parent.world.branch_id
    assert facts(fork) == facts(parent) and fork.world.fingerprint != parent.world.fingerprint
    assert repo.get_branch_revision_state(branch_id=source.branch_id).saved_revision.revision_id == source.revision_id
    assert repo.get_run_container(run_id=source.run_id).viewer_branch_id == source.branch_id
    return dict(revision=fork.saved.revision_id, shared_preseason=True, exact_retry=True,
                unchanged_parent=True, unchanged_viewer=True)


def execute(root):
    source = copy_reference_source(repository_root=Path.cwd(), destination=root / "world-packages/official_fax_world")
    url = f"sqlite:///{root / 'trial.db'}"
    points = root / "fax-test-points-v1.json"
    with _configured_server(url, source.root.parent, points) as server:
        configure_fax_test_points(server, root)
        a = create(server, source, "alpha")
        b = create(server, source, "beta")
        report = comparison(a, b)
        OUT.write_text(json.dumps(report, indent=2))
        report["fork"] = reviewed_fork(server.app.state.runtime.repository, a)
        OUT.write_text(json.dumps(report, indent=2))
    with _configured_server(url, source.root.parent, points) as restarted:
        repo = restarted.app.state.runtime.repository
        for side in (a, b):
            revision = side.saved
            reloaded = load(repo, revision.run_id, revision.branch_id, revision.revision_id)
            assert reloaded.world == side.world
        fork = repo.get_branch_saved_revision(revision_id=report["fork"]["revision"])
        reopened = load(repo, fork.run_id, fork.branch_id, fork.revision_id)
        assert facts(reopened) == facts(a)
        assert reopened.world.initial_turn_pro == a.world.initial_turn_pro
    assert compute_source_tree_hash(source.root) == source.source_tree_hash
    report.update(reopened_worlds=3, source_unchanged=True)
    print("OPENING_RESULT", json.dumps(report), flush=True)
    OUT.write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    assert __debug__
    with TemporaryDirectory() as name:
        execute(Path(name).resolve())
