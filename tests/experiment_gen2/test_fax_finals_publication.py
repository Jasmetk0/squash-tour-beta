"""Publication, ownership and direct winner guards on the Gen II Finals path."""

from types import SimpleNamespace

import pytest

from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID, FaxReferenceFinalsPlan
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import fax_finals_notice as bulletin
from beta_engine.experiment_gen2.fax_finals_race import cutoff_inputs, winner
from tests.support.fax_reference import fax_finals_plan


pytestmark = pytest.mark.pr_critical


@pytest.fixture
def signed_notice(monkeypatch):
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    assert canonical_hash(plan.model_dump(mode="json")) == bulletin.PLAN
    event = SimpleNamespace(
        event_id=FINALS_ID, event_name="FAX Test Finals", category="FINALS", host_country=plan.host_country,
    )
    at = plan.planned_announcement()
    expected = bulletin.notice(plan, event)
    transition = SimpleNamespace(
        target_week=at, command_id="published", ranking_fingerprint="a" * 64,
        public_event={
            "source_command_id": "published", "announced_edition_ids": [FINALS_ID],
            "ranking_fingerprint": "a" * 64, "week": at.model_dump(mode="json"),
            "fax_finals_announcement": expected.copy(),
        },
    )
    receipt = SimpleNamespace(
        command_id="published",
        result={"action": "transition", "impact": {"fax_finals_announcement": expected.copy()}},
    )
    signed = SimpleNamespace(transitions=(transition,), receipts=(receipt,))
    runtime = SimpleNamespace(signed=signed, history_receipt=lambda _: None)
    monkeypatch.setattr(bulletin, "planned", lambda _: (None, plan, event))
    return runtime, transition, receipt


def test_recover_closed_announcement_from_its_own_receipt(signed_notice):
    runtime, transition, receipt = signed_notice
    expected = bulletin.publication(runtime)
    assert expected[2] is transition and expected[3]["play_week"]["week"] == 61
    runtime.signed.receipts = ()
    runtime.history_receipt = lambda key: receipt if key == receipt.command_id else None
    assert bulletin.publication(runtime) == expected


@pytest.mark.parametrize("damage", ["missing", "duplicate", "absent", "late", "ranking", "forged", "other"])
def test_calendar_plan_cannot_replace_the_actual_publication(signed_notice, damage):
    runtime, transition, receipt = signed_notice
    public = transition.public_event
    if damage == "missing":
        runtime.signed.receipts = ()
    elif damage == "duplicate":
        public["announced_edition_ids"].append(FINALS_ID)
    elif damage == "absent":
        runtime.signed.transitions = ()
    elif damage == "late":
        public["week"]["week"] = 61
    elif damage == "ranking":
        public["ranking_fingerprint"] = "b" * 64
    elif damage == "forged":
        receipt.result["impact"]["fax_finals_announcement"]["host_country"] = "XXX"
    else:
        public["source_command_id"] = "other-command"
    with pytest.raises(ValueError):
        bulletin.publication(runtime)


@pytest.mark.parametrize("foreign", ["run_id", "branch_id"])
def test_reject_foreign_professional_roster(signed_notice, foreign):
    runtime, transition, _ = signed_notice
    runtime.run_id, runtime.branch_id = "run", "branch"
    life = SimpleNamespace(
        run_id="run", branch_id="branch", policy=SimpleNamespace(requires_turn_pro=True),
        week=transition.target_week,
    )
    setattr(life, foreign, "foreign")
    runtime.history_at = lambda _: (life, None)
    runtime.ranking_at = lambda _: SimpleNamespace(
        run_id="run", branch_id="branch", fingerprint=transition.ranking_fingerprint, week=life.week,
    )
    with pytest.raises(ValueError, match="owner"):
        cutoff_inputs(runtime, transition)


@pytest.fixture
def final():
    topology = SimpleNamespace(terminal_group_id="final")
    plan = SimpleNamespace(topology=topology, match_seed=lambda key: 13)
    binding = SimpleNamespace(plan=lambda draw: plan, saved_revision_id="draw")
    owner = dict(run_id="run", branch_id="branch")
    authority = SimpleNamespace(canonical_binding=binding, draw=SimpleNamespace(**owner),
                                result_confirmed=True, edition=SimpleNamespace(week=2))
    match = SimpleNamespace(**owner, match_id="final", week=2, seed=13, source_saved_head="draw",
                            result=SimpleNamespace(winner_player_id="champion"))
    return SimpleNamespace(**owner, history_edition=lambda _: authority,
                           match_detail=lambda key: match if key == "final" else None)


def test_direct_winner_must_win_the_unique_topology_final(final):
    runtime = final
    event = "FAX-ACCEPT-WT-003"
    result = {"winner_player_id": "champion", "match_ids": ["final", "semi"]}
    assert winner(runtime, event, result) == (event, "champion")
    with pytest.raises(ValueError, match="champion"):
        winner(runtime, event, dict(result, winner_player_id="runner-up"))
    for ids in (["semi"], ["final", "final"]):
        with pytest.raises(ValueError, match="unique championship"):
            winner(runtime, event, dict(result, match_ids=ids))


@pytest.mark.parametrize("field", ["run_id", "branch_id", "match_id", "seed", "week", "source_saved_head"])
def test_winning_player_alone_does_not_bind_the_match(final, field):
    setattr(final.match_detail("final"), field, "other")
    with pytest.raises(ValueError, match="another Run or Branch|Detached championship"):
        winner(final, "FAX-ACCEPT-WT-003", {"winner_player_id": "champion", "match_ids": ["final"]})
