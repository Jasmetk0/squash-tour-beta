"""Fresh test-only history. One native Run, real MatchEngine and cold W6."""

import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import pytest

from tests.api.test_fax_native_following import _history, _play_week, _verify_saved
from tests.api.test_fax_native_opening import _digest, _http, _restart, _save, _tour
from tests.api.test_fax_opening_competition import _prepared_pair
from tests.support.fax_reference import compute_source_tree_hash
from tools.gen2_benchmark_memory import peak_rss_kib

pytestmark = pytest.mark.smoke
IDS = tuple(f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 8))
PLAY = (IDS[:2], IDS[2:3], IDS[3:4], IDS[4:6], IDS[6:])
DRAW = (IDS[:3], IDS[3:4], IDS[4:6], IDS[6:], ())


@dataclass(frozen=True)
class _SavedWeek:
    head: str
    ranking_input: str


def _cold(tmp_path, scope, tables, saved):
    head = saved.head
    ranking_input = saved.ranking_input
    with _restart(tmp_path) as server:
        view = _http(_tour(server, scope))
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert view["state"]["week"]["week"] == 6
        assert view["state"]["rankings"][0]["input_fingerprint"] == ranking_input
        assert view["transition_blockers"] == ["saved_draw_required:FAX-ACCEPT-WT-008"]
        _verify_saved(server, scope, head, view, tables, PLAY)
        print(
            "Saved W6",
            scope,
            head,
            view["tour_fingerprint"],
            view["transition_blockers"],
            flush=True,
        )
    print("Peak MiB, cold W6", peak_rss_kib() >> 10, flush=True)


def _played(tmp_path):
    with _prepared_pair(tmp_path, history_stage="history-seven") as (
        server,
        scope,
        history,
        health,
        stage,
        tables,
        source,
    ):
        url = _tour(server, scope)
        head = health["saved_revision_id"]
        ranking_input = _history(server, scope, head, history, PLAY)
        before = _digest(tmp_path)
        stage("history-seven", head, 409)
        assert _digest(tmp_path) == before
        head = _save(url, stage("native", head))
        for week, (due, expected) in enumerate(zip(PLAY, DRAW, strict=True), 1):
            view = _http(url)
            assert view["saved"] and view["saved_head_revision_id"] == head
            assert view["state"]["rankings"][0]["input_fingerprint"] == ranking_input
            assert {
                b
                for b in view["transition_blockers"]
                if b.startswith("saved_draw_required:")
            } == {"saved_draw_required:" + eid for eid in expected}
            head = _play_week(url, view, week, due, expected=expected)
            print("Saved", week + 1, head, flush=True)
    print("Peak MiB, playing", peak_rss_kib() >> 10, flush=True)
    return scope, tables, _SavedWeek(head, ranking_input), source.root, source.source_tree_hash


def _in_own_process(work, *args):
    with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn")) as pool:
        return pool.submit(work, *args).result()


def test_native_seven_editions(tmp_path):
    """The played career must be gone from memory before the cold process reads all of it again."""
    scope, tables, saved, root, tree_hash = _in_own_process(_played, tmp_path)
    _in_own_process(_cold, tmp_path, scope, tables, saved)
    assert compute_source_tree_hash(root) == tree_hash
