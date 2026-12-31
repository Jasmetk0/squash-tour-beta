"""``edition_results`` of a real finished ranked Edition with kept digests and awards."""
import hashlib
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from beta_engine.application import calendar_tour_evidence
from beta_engine.domain.tournaments import calendar_tour
from beta_engine.domain.tournaments import inspection_inputs as inputs
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    NativeCanonicalTournamentResult,
)
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.application import test_canonical_knockout_feeders as feeders


@pytest.fixture(scope="module")
def text(tmp_path_factory):
    source = feeders.fax_inputs.fax_source.__wrapped__(tmp_path_factory)
    ranking = feeders.fax_inputs.ranking_snapshot(feeders.fax_inputs.PLAYERS)
    plan, matches, *_ = feeders.played(feeders.feeder_plan(source, ranking, 24, authored_points=True))
    draw, given = plan.source.draw, plan.source.draw_input
    main = draw.main.bracket_size.bit_length() - 1
    qualification = draw.qualification_brackets[0].bracket_size.bit_length() - 1
    return NativeCanonicalTournamentResult(
        schema_version="native_canonical_tournament_result.v2",
        run_id=draw.run_id, branch_id=draw.branch_id, tournament_id=draw.event_id,
        week=matches[-1].week, command_id="c", source_saved_head=plan.source_saved_revision_id,
        source_checkpoint_fingerprint="0" * 64, seed=1, operator_label="o", audit_reason="r",
        request_fingerprint="1" * 64, edition_authority_fingerprint="2" * 64,
        entrant_ids=tuple(sorted((*given.direct_main_player_ids, *given.wild_card_player_ids,
                                  *given.qualification_player_ids))),
        matches=tuple(sorted(matches, key=lambda m: m.match_id)), draw=draw,
        binding=NativeCanonicalDrawBinding.from_plan(plan, NativeCanonicalRoundSchedule(
            qualification=tuple(range(1, qualification + 1)),
            main=tuple(range(qualification + 1, qualification + 1 + main)))),
    ).model_dump_json()


def content(record):
    """A guard of the content that is not its canonical text, like the compiled one."""
    return hashlib.sha256(b"content" + inputs.dumped_bytes(record)).digest()


@pytest.fixture
def event(text):
    return lambda: NativeCanonicalTournamentResult.model_validate_json(text)


@pytest.fixture
def results(monkeypatch, event):
    monkeypatch.setattr(calendar_tour, "is_canonical_edition", lambda _: True)
    first = event()
    authority = SimpleNamespace(
        tournament_fingerprint=first.fingerprint, execution_fingerprint=first.edition_authority_fingerprint,
        canonical_binding=first.binding, draw=first.draw,
        edition=SimpleNamespace(ranked=True, fingerprint="3" * 64, week=first.week, validity_weeks=61),
    )

    def read(value, memo=None):
        with inputs.inspection_inputs(terminal_digests=memo, match_guard=content) if memo is not None else nullcontext():
            return calendar_tour.edition_results(authority, value)

    read.authority = authority
    return read


def test_kept_awards_give_the_same_results_as_a_complete_calculation(results, event, monkeypatch):
    expected = results(event())
    assert len(expected) > 30 and sum(row.main_points for row in expected) > 0
    memo, built = inputs.TerminalDigests(), []
    original = NativeCanonicalTournamentResult.ranking_awards.func
    monkeypatch.setattr(NativeCanonicalTournamentResult.ranking_awards, "func",
                        lambda value: built.append(1) or original(value))
    same = event()
    assert results(same, memo) == results(same, memo) == results(event(), memo) == expected
    assert (len(built), memo.misses, memo.hits) == (1, 1, 2)


def test_a_page_after_the_edition_uses_the_awards_of_its_results(results, event, monkeypatch):
    monkeypatch.setattr(calendar_tour_evidence, "is_cross_week", lambda _: False)
    results.authority.edition.__dict__.update(edition_id="e", schema_version="calendar_tournament_edition.v4")
    expected, _ = calendar_tour_evidence.project_edition(results.authority, event(), ())
    assert len({row["stage"] for row in expected["results"]}) > 3
    built, original = [], NativeCanonicalTournamentResult.ranking_awards.func
    monkeypatch.setattr(NativeCanonicalTournamentResult.ranking_awards, "func",
                        lambda value: built.append(1) or original(value))
    memo = inputs.TerminalDigests()
    results(event(), memo)
    with inputs.inspection_inputs(terminal_digests=memo, match_guard=content):
        assert calendar_tour_evidence.project_edition(results.authority, event(), ())[0] == expected
    assert len(built) == 1


def test_changed_awards_are_calculated_again_even_on_the_same_edition(results, event):
    expected, memo, value = results(event()), inputs.TerminalDigests(), event()
    value.ranking_awards[0].__dict__["ranking_points_awarded"] = 9999
    assert results(value, memo) == expected
    (awards, _), = memo._awards.values()
    awards[0].__dict__["ranking_points_awarded"] = 9999
    assert results(value, memo) == results(event(), memo) == expected


def test_a_live_career_reads_each_match_once_for_an_event_with_its_own_awards(results, event):
    """The guard of a match is a complete reading, and W52 publishes all finished Editions again every week."""
    reads = []

    def counted(value):
        reads.append(id(value))
        return content(value)

    def cost(memo, value):
        reads.clear()
        with inputs.inspection_inputs(terminal_digests=memo, match_guard=counted):
            found = calendar_tour.edition_results(results.authority, value)
        return found, len(reads) / len(value.matches)

    live, replay, value = inputs.TerminalDigests(own_awards=True), inputs.TerminalDigests(), event()
    expected, _ = cost(live, value)
    cost(replay, value)
    assert cost(live, value) == (expected, 1)
    assert cost(replay, value) == (expected, 2)
    assert cost(live, event())[0] == expected  # another copy of the event uses the kept awards
    sets, winner = value.matches[0].result.sets_won, value.matches[0].result.winner_player_id
    sets[winner] += 1
    with pytest.raises(ValueError, match="differs from its exact terminal source"):
        cost(live, value)


@pytest.mark.parametrize("own", [True, False])
def test_only_a_replay_calculates_awards_apart_from_the_event(own):
    rt = object.__new__(L5Runtime)
    rt._replay, rt._native_writer = not own, None
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", "1")
        memo = rt._terminal_digests()
        assert memo.own_awards is own and rt._terminal_digests() is memo
        rt._replay = own
        assert rt._terminal_digests().own_awards is not own


@pytest.mark.parametrize("moment", ["digest", "awards"])
def test_a_score_changed_only_for_a_moment_is_refused(moment, results, event, monkeypatch):
    memo, value = inputs.TerminalDigests(), event()
    expected = results(value, memo)
    assert results(value, memo) == expected and memo.hits == 1
    sets, winner = value.matches[0].result.sets_won, value.matches[0].result.winner_player_id
    if moment == "digest":  # already there when the digest is read
        sets[winner] += 1
        with pytest.raises(ValueError, match="differs from its exact terminal source"):
            results(value, memo)
        sets[winner] -= 1
    else:
        def changed(*args):
            sets[winner] += 1
            try:
                return inputs.terminal_awards(*args)
            finally:
                sets[winner] -= 1

        with monkeypatch.context() as patch, pytest.raises(ValueError, match="Match changed"):
            patch.setattr(calendar_tour, "terminal_awards", changed)
            results(value, memo)
    assert results(value, memo) == expected


def test_points_changed_after_the_digest_was_read_are_refused_with_warm_awards(results, event, monkeypatch):
    memo, value = inputs.TerminalDigests(), event()
    expected = results(value, memo)
    table = value.binding.source_event.ranking_points_table
    stage = next(iter(table))

    def changed(*args):
        table[stage] += 1000
        try:
            return inputs.terminal_awards(*args)
        finally:
            table[stage] -= 1000

    with monkeypatch.context() as patch, pytest.raises(ValueError):
        patch.setattr(calendar_tour, "terminal_awards", changed)
        results(value, memo)
    assert results(value, memo) == expected


def test_a_changed_match_is_refused_with_warm_digests(results, event):
    memo, value = inputs.TerminalDigests(), event()
    results(value, memo)
    result = value.matches[0].result
    result.__dict__["winner_player_id"], result.__dict__["loser_player_id"] = (
        result.loser_player_id, result.winner_player_id)
    with pytest.raises(ValueError, match="differs from its exact terminal source"):
        results(value, memo)
