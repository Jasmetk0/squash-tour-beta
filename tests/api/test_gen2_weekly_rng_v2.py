"""Independent HTTP Save/Restore and cold replay for opt-in weekly RNG."""

import json
import subprocess
import sys
from contextlib import closing

from tests.api.test_gen2_admin_restore import _body, _path, _restore, _rows
from tests.api.test_gen2_internal import call, serve
from tests.api.test_gen2_native_creation import run_cli
from tests.api.test_gen2_native_slot_order import _request_to_play
from tests.api.test_gen2_native_sporting import (
    EVENT,
    FORK,
    FORK_REVISION,
    _assert_same_sporting_state,
    _head,
    _package,
    _save,
    _step,
)
from tests.support import gen2_http as internal_test

# Stable receipt identities from the initial observed synthetic witness. The
# API still verifies, persists and audits each full signed input as usual.
_RECEIPT_IDS = (
    (
        "c9bbcd117cda490cbaeb943a01474923",
        "249417de41834d22b04520b5c187e7bf",
        "5df4eb2421c54b3b9cdfce27661fdff2",
        "86106eafbabf4ca78fe42769845d5ab6",
    ),
    (
        "de12304d954640208cf2a4ce1c254213",
        "d8b59ba3d61d4229b7eaf58367e88d96",
        "df7a88fd30e9402eb2c4b4faa13e05f6",
        "0637506cdb764b33ab2827d96cb53688",
    ),
    ("4f853254ba1d49d68f1f0969abfc85c3",),
    (
        "7acd69124d674071a8e769b9b09c804b",
        "ac4b4bbed424424ea38c4d747a02ad4d",
        "effdb324cd7149a6b7f1fb433a745c8e",
        "82f16f9dae574e97bdf7bb912a69cee0",
    ),
)
_MODULE = "tests.api.test_gen2_weekly_rng_v2"
_SERVER = """
import sys
from uuid import UUID
from beta_engine.experiment_gen2 import internal
internal.configure_internal_runtime()
from beta_engine.api import gen2_admin
receipt_ids = iter(sys.argv.pop(1).split(','))
gen2_admin.uuid4 = lambda: UUID(next(receipt_ids))
internal.main()
"""
_MATCH_SIGNATURE_PATHS = {
    "canonical_projections.[].source_sporting_fingerprint",
    "command_id",
    "effects.[].result_fingerprint",
    "log_anchor_hash",
    "request_fingerprint",
    "result.rally_log.events.[].event_hash",
    "result.rally_log.events.[].previous_event_hash",
    "result.rally_log.input_snapshot_hash",
    "result.rally_log.match_log_hash",
    "result.timeline_log.events.[].event_hash",
    "result.timeline_log.events.[].previous_event_hash",
    "result.timeline_log.events.[].rally_event_hash",
    "result.timeline_log.input_snapshot_hash",
    "result.timeline_log.match_log_hash",
    "result.stamina_log.match_log_hash",
    "result.stamina_log.timeline_log_hash",
    "result.stamina_log.transitions.[].previous_transition_hash",
    "result.stamina_log.transitions.[].source_timeline_event_hash",
    "result.stamina_log.transitions.[].transition_hash",
    "source_checkpoint_fingerprint",
    "source_saved_head",
}


# Keep the historical creation inputs byte-for-byte; the shared fixture was refactored.
def _draw_native_cup(database, source):
    package = _package()
    source.write_text(json.dumps(package), encoding="utf-8")
    args = (
        "create",
        database,
        "--name",
        "Native slot order",
        "--world",
        "official_fax_world",
        "--experimental-weekly-rng",
        "logical-week.v2",
        "--players",
        "8",
        "--seed",
        "802",
        "--year",
        "2030",
        "--edition-package",
        source,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not database.exists()
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert created == {**preview, "preview_only": False, "root": created["root"]}
    run, branch = created["run_id"], created["branch_id"]
    owner = ("--run", run, "--branch", branch)
    route = f"/admin/runs/{run}/branches/{branch}/calendar-tour"
    with serve(database, *owner) as (base, health):
        assert health["engine"] == "gen2"
        url = base + route
        _step(url, "create-edition", "schedule", data=package["entities"][0]["payload"])
        _save(url)
        for week in (2, 3):
            _step(url, "transition", f"open-w{week}")
            _save(url)
        players = call("GET", url, 200)["players"]
        assert len(players) == 8
        # Exact reviewed generated professionals for this signed v2 genesis.
        entrants = [
            "P-2030-BOG-0001",
            "P-2030-GER-0001",
            "P-2030-GER-0002",
            "P-2030-GER-0004",
        ]
        assert set(entrants) <= {p["player_id"] for p in players}
        _step(url, "submit", "submit", edition_id=EVENT, data={"player_ids": entrants})
        _step(url, "approve", "approve", edition_id=EVENT)
        _step(url, "draw", "draw", edition_id=EVENT)
        draw = _save(url)
    assert draw["state"]["week"]["week"] == 3
    assert not draw["edition_evidence"].get(EVENT, {}).get("matches")
    return created["revision_id"], owner, route, draw, entrants


def _difference_paths(a, b, parent=""):
    """Keep every value in scope except individually named, independently audited links."""
    if a == b:
        return set()
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        return set().union(
            *(_difference_paths(a[k], b[k], parent + k + ".") for k in a)
        )
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return set().union(
            *(_difference_paths(x, y, parent + "[].") for x, y in zip(a, b))
        )
    return {parent.rstrip(".")}


def _capture(database, owner, head, ids):
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            _MODULE,
            "inspect",
            str(database),
            owner[1],
            owner[3],
            head,
            *ids,
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return json.loads(result.stdout)


def _publish_cup(url, draw):
    # Reuse the same reviewed command IDs (and seed) after Restore. They are
    # idempotent on their own active history, not globally consumed forever.
    next_semis = _request_to_play(url, draw, "next-slot", "rewound-semifinals")
    semis = call("POST", url + "/execute", 201, next_semis)["match_ids"]
    assert len(set(semis)) == len(semis) == 2
    _save(url)
    final = _step(url, "next-slot", "rewound-final")["match_ids"]
    assert len(final) == 1
    _save(url)
    _step(url, "confirm-result", "rewound-confirm", edition_id=EVENT)
    _save(url)
    _step(url, "transition", "rewound-publication")
    published = _save(url)
    assert published["state"]["week"]["week"] == 4
    ranking = published["state"]["rankings"][-1]["rows"]
    assert [row["points"] for row in ranking if row["points"]] == [100, 60, 30, 30]
    matches = published["edition_evidence"][EVENT]["matches"]
    assert {m["match_id"] for m in matches} == {*semis, *final}
    assert matches and all(m["rally_count"] > 0 for m in matches)
    return published, [*semis, *final], next_semis


def _replay_from_fork(database, owner, draw_id, expected):
    subprocess.run(
        [
            sys.executable,
            "-m",
            _MODULE,
            "fork",
            str(database),
            owner[1],
            owner[3],
            draw_id,
        ],
        check=True,
        timeout=120,
    )
    pointer_owner = ("--run", owner[1], "--branch", "weekly-rng-v2-fork")
    result = run_cli("audit", database, *pointer_owner)
    assert result["head"] == "logical-fork-saved-3"
    assert result["steps"] == 10 and result["anchor"] == "not-used"
    cold = _capture(database, pointer_owner, result["head"], [])["advance"]
    for key in (
        "weekly_rng",
        "completed_players",
        "developed_players",
        "recovered_players",
        "target_players",
    ):
        assert cold[key] == expected[key], key
    assert (
        cold["source_checkpoint_fingerprint"]
        != expected["source_checkpoint_fingerprint"]
    )


def _play_fork(database, run, branch, draw_id):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    pointer = "weekly-rng-v2-fork"
    with closing(L5Store(database, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch)) as parent:
            before = (parent.head_id, parent.head_root)
            target = next(item for item in parent.ancestors() if item[0] == draw_id)
            parent.fork(
                pointer,
                "weekly-rng-fork-root",
                target_saved=target,
                reviewed_version=store.db.execute("PRAGMA data_version").fetchone()[0],
            )
        with closing(L5Runtime.open(store, run, branch, pointer=pointer)) as child:
            assert child.world.weekly_rng == "logical-week.v2"
            for ix, (action, name, edition) in enumerate(
                (
                    ("next-slot", "rewound-semifinals", None),
                    ("next-slot", "rewound-final", None),
                    ("confirm-result", "rewound-confirm", EVENT),
                    ("transition", "rewound-publication", None),
                )
            ):
                command = CalendarTourCommand(
                    action=action,
                    command_id=name,
                    edition_id=edition,
                    seed=231,
                    expected_saved_head=child.head_id,
                    expected_checkpoint_fingerprint=child.cp_fp,
                    expected_tour_fingerprint=child.tour_fingerprint,
                    operator_label="Admin",
                    audit_reason="Reviewed actual configured native Tour operation",
                )
                preview = child.preview(command)[0]
                child.execute(
                    {
                        "command": command.model_dump(mode="json"),
                        "expected_preview_fingerprint": preview["preview_fingerprint"],
                        "explicit_confirmation": True,
                    }
                )
                child.save(f"logical-fork-saved-{ix}")
        assert store.branch_head(run, branch) == before


def test_native_restore_cold_replay_reproduces_owned_publication(tmp_path, monkeypatch):
    # The signed-history witness compares the full published evidence,
    # contributions and ranking history, not the on-demand overview.
    # Keep the caller's other profile switches and the independent audit.
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
    ids_by_start = iter(_RECEIPT_IDS)
    invoke = internal_test.invoke

    def stable_test_receipts(*args):
        if args[0] != "serve":
            return invoke(*args)
        return [
            sys.executable,
            "-c",
            _SERVER,
            ",".join(next(ids_by_start)),
            *map(str, args),
        ]

    monkeypatch.setattr(internal_test, "invoke", stable_test_receipts)
    database = tmp_path / "career.sqlite"
    root, owner, route, draw, entrants = _draw_native_cup(
        database, tmp_path / "edition.json"
    )
    draw_id = draw["saved_head_revision_id"]

    with serve(database, *owner) as (base, _):
        url = base + route
        published, matches, old_request = _publish_cup(
            url, {**draw, "draft_version": 0}
        )
        old_head = published["saved_head_revision_id"]
        old_detail = call("GET", _path(url, old_head), 200)
        assert old_detail["is_branch_head"]
    original = _capture(database, owner, old_head, matches)
    assert run_cli("audit", database, *owner) == {
        "started_at": root,
        "head": old_head,
        "anchor": "not-used",
        "steps": 10,
        "revisions": 8,
    }

    # Real immutable alternate whose new revision is outside the original
    # pointer's authenticated ancestry, even though its sporting payload agrees.
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.api.test_gen2_native_sporting",
            str(database),
            owner[1],
            owner[3],
            old_head,
            *matches,
        ],
        check=True,
        timeout=120,
    )
    sibling_head = _head(database, FORK)
    assert sibling_head[0] == FORK_REVISION

    with serve(database, *owner) as (base, _):
        url = base + route
        assert call("GET", url, 200) == {**published, "draft_version": 0}
        original_rows = _rows(database)
        restore_route = _path(url, draw_id)
        review = call("GET", restore_route + "/restore-preflight", 200)
        assert review["review"]["expected_head_revision_id"] == old_head
        assert review["review"]["expected_head_root"] == old_detail["root"]
        foreign = _path(url, FORK_REVISION)
        call("GET", foreign + "/restore-preflight", 409)
        call("POST", foreign + "/restore", 409, _body(review))
        assert _rows(database) == original_rows

        restored = _restore(url, draw_id, review)
        assert restored not in {draw_id, old_head, FORK_REVISION}
        view = call("GET", url, 200)
        assert view["saved"] and view["saved_head_revision_id"] == restored
        _assert_same_sporting_state(view, draw)
        assert call("GET", _path(url, old_head), 200) == {
            **old_detail,
            "is_branch_head": False,
        }
        assert _head(database, FORK) == sibling_head

    with serve(database, *owner) as (base, _):
        url = base + route
        reopened = call("GET", url, 200)
        assert reopened == view and reopened["draft_version"] == 0
        clean = _rows(database)
        call("POST", _path(url, draw_id) + "/restore", 409, _body(review))
        # The old request belongs to a different Saved HEAD even though the
        # restored draw has identical sporting inputs. It cannot be returned
        # as a successful retry from the abandoned future.
        call("POST", url + "/execute", 409, old_request)
        assert _rows(database) == clean and call("GET", url, 200) == reopened

        replayed, repeated_matches, new_request = _publish_cup(url, reopened)
        assert repeated_matches == matches
        assert new_request["command"] == {
            **old_request["command"],
            "expected_saved_head": restored,
        }
        assert (
            new_request["expected_preview_fingerprint"]
            != old_request["expected_preview_fingerprint"]
        )
        new_head = replayed["saved_head_revision_id"]
        assert {
            row["player_id"]
            for row in replayed["state"]["rankings"][-1]["rows"]
            if row["points"]
        } == set(entrants)
        assert call("GET", _path(url, old_head), 200) == {
            **old_detail,
            "is_branch_head": False,
        }
        ids = [
            row["revision_id"]
            for row in call("GET", url + "/saved-revisions", 200)["saved_revisions"]
        ]
        assert (
            ids[0] == root
            and ids[-6:-4] == [old_head, restored]
            and ids[-1] == new_head
        )
        assert FORK_REVISION not in ids

    assert _head(database, FORK) == sibling_head
    assert run_cli("audit", database, *owner) == {
        "started_at": root,
        "head": new_head,
        "anchor": "not-used",
        "steps": 14,
        "revisions": 13,
    }
    repeated = _capture(database, owner, new_head, matches)
    # Every signed path is already verified within its own history by audit.
    # Between histories, only these exact provenance fields may differ.
    assert _difference_paths(original["matches"], repeated["matches"]) <= {
        "[]." + name for name in _MATCH_SIGNATURE_PATHS
    }
    assert replayed["state"]["week"] == published["state"]["week"]
    assert _difference_paths(
        replayed["edition_evidence"], published["edition_evidence"]
    ) <= {
        f"{EVENT}.results.[].source_fingerprint",
    }
    assert _difference_paths(replayed["contributions"], published["contributions"]) <= {
        f"{player_id}.[].source_fingerprint" for player_id in entrants
    }
    assert _difference_paths(
        replayed["state"]["rankings"], published["state"]["rankings"]
    ) <= {
        "[].input_fingerprint",
        "[].rows.[].counted_results.[].source_fingerprint",
    }

    a, b = original["advance"], repeated["advance"]
    for key in (
        "seed",
        "policy",
        "completed_week",
        "target_week",
        "completed_players",
        "played_counts",
    ):
        assert a[key] == b[key], key
    assert a["weekly_rng"] == b["weekly_rng"] == "logical-week.v2"
    assert a["source_checkpoint_fingerprint"] != b["source_checkpoint_fingerprint"]
    assert a["developed_players"] == b["developed_players"]
    assert a["recovered_players"] == b["recovered_players"]
    p = next(p for p in a["completed_players"] if p["player_id"] == "P-2030-GER-0004")
    from beta_engine.domain.players.sporting import _roll

    rolls = [
        _roll(
            a["policy"]["policy_id"],
            advance["source_checkpoint_fingerprint"],
            a["seed"],
            p["player_id"],
            "Positioning",
            modulus=520_000,
        )
        for advance in (a, b)
    ]
    differences = [
        (p["player_id"], name, v, w)
        for p, q in zip(a["target_players"], b["target_players"], strict=True)
        for (name, v), (_, w) in zip(p["attributes"], q["attributes"], strict=True)
        if v != w
    ]
    if a["target_players"] != b["target_players"]:
        raise AssertionError(
            f"Re-signed continuation changed W4 player state; attribute differences: {differences}; "
            f"caller seed {a['seed']}, checkpoint-bound Positioning rolls {rolls}. "
            "Both histories passed independent, anchor-free replay (10 steps/8 revisions; "
            "14 steps/13 revisions including Restore)."
        )

    _replay_from_fork(database, owner, draw_id, a)


if __name__ == "__main__":
    from beta_engine.experiment_gen2 import internal

    internal.configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    _, _, path, run, branch, expected_head, *ids = sys.argv
    if sys.argv[1] == "fork":
        _play_fork(path, run, branch, expected_head)
        sys.exit(0)
    if branch == "weekly-rng-v2-fork":
        pointer, branch = branch, None
    else:
        pointer = branch
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(
            L5Runtime.open(
                store,
                run,
                branch
                or store.read_header(run, *store.branch_head(run, pointer))[
                    "sporting_branch_id"
                ],
                pointer=pointer,
            )
        ) as runtime,
    ):
        assert runtime.head_id == expected_head
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not store.db.execute("PRAGMA foreign_key_check").fetchall()
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        advance = next(
            event.advance
            for event in reversed(runtime.cp.events)
            if hasattr(event, "advance")
        )
        print(
            json.dumps(
                {
                    "matches": [
                        runtime.match_detail(mid).model_dump(mode="json") for mid in ids
                    ],
                    "advance": advance.model_dump(mode="json"),
                }
            )
        )


def test_weekly_rng_default_is_review_bound_and_unknown_version_is_rejected(tmp_path):
    destination = tmp_path / "career.sqlite"
    args = (
        "create",
        destination,
        "--name",
        "Weekly RNG negative control",
        "--world",
        "official_fax_world",
        "--players",
        "8",
        "--seed",
        "802",
    )
    review = run_cli(*args)
    assert review["command"]["weekly_rng"] == "logical-week.v2"
    assert review == run_cli(*args, "--experimental-weekly-rng", "logical-week.v2")
    legacy = run_cli(*args, "--weekly-rng", "checkpoint.v1")
    assert "weekly_rng" not in legacy["command"]
    assert legacy["preview_fingerprint"] != review["preview_fingerprint"]
    for mode, extra, message in (
        (
            "logical-week.v2",
            ("--confirm", legacy["preview_fingerprint"]),
            "Creation inputs changed",
        ),
        (
            "checkpoint.v1",
            ("--confirm", review["preview_fingerprint"]),
            "Creation inputs changed",
        ),
        ("unknown", (), "invalid choice"),
    ):
        result = subprocess.run(
            internal_test.invoke(*args, "--experimental-weekly-rng", mode, *extra),
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode != 0 and message in result.stderr
        assert not destination.exists()


def test_weekly_rng_opt_in_survives_cold_season_transition(tmp_path):
    destination = tmp_path / "career.sqlite"
    args = (
        "create",
        destination,
        "--name",
        "Weekly RNG rollover",
        "--world",
        "official_fax_world",
        "--players",
        "8",
        "--seed",
        "802",
        "--weeks",
        "2",
        "--offset",
        "2",
        "--year",
        "2030",
        "--seasons",
        "2",
        "--experimental-weekly-rng",
        "logical-week.v2",
    )
    preview = run_cli(*args)
    assert preview["command"]["weekly_rng"] == "logical-week.v2"
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    run, branch = created["run_id"], created["branch_id"]
    owner = ("--run", run, "--branch", branch)
    path = f"/admin/runs/{run}/branches/{branch}/calendar-tour"
    with serve(destination, *owner) as (base, _):
        _step(base + path, "transition", "advance-to-w2")
        before = _save(base + path)
        assert before["state"]["week"]["week"] == 2
    with serve(destination, *owner) as (base, _):
        assert call("GET", base + path, 200) == {**before, "draft_version": 0}
        _step(base + path, "season-transition", "advance-to-season-2")
        after = _save(base + path)
        assert (
            after["state"]["week"]["season_index"],
            after["state"]["week"]["week"],
        ) == (1, 1)
    audit = run_cli("audit", destination, *owner)
    assert audit["anchor"] == "not-used" and audit["steps"] == 2
    assert audit["head"] == after["saved_head_revision_id"]
    advance = _capture(destination, owner, audit["head"], [])["advance"]
    assert advance["weekly_rng"] == "logical-week.v2" and advance["seed"] == 231


def test_weekly_rng_v2_recovers_exact_journal_after_interrupted_save(tmp_path):
    import http.client
    import urllib.error

    import pytest

    from tests.support.gen2_http import save_request, serve_process

    destination = tmp_path / "career.sqlite"
    args = (
        "create",
        destination,
        "--name",
        "Weekly RNG interrupted save",
        "--world",
        "official_fax_world",
        "--players",
        "8",
        "--seed",
        "802",
        "--experimental-weekly-rng",
        "logical-week.v2",
    )
    preview = run_cli(*args)
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    run, branch = created["run_id"], created["branch_id"]
    owner = ("--run", run, "--branch", branch)
    path = f"/admin/runs/{run}/branches/{branch}/calendar-tour"
    with serve_process(destination, *owner, crash_at="save_before_commit") as (
        base,
        _,
        process,
    ):
        _step(base + path, "transition", "interrupted-w2")
        pending = call("GET", base + path, 200)
        assert (
            not pending["saved"]
            and pending["saved_head_revision_id"] == created["revision_id"]
        )
        persisted = _rows(destination)
        with pytest.raises(
            (
                http.client.RemoteDisconnected,
                ConnectionResetError,
                urllib.error.URLError,
            )
        ):
            call("POST", base + path + "/save", 201, save_request(pending))
        assert process.wait(timeout=10) != 0
    assert _rows(destination) == persisted
    with serve(destination, *owner) as (base, _):
        recovered = call("GET", base + path, 200)
        assert recovered["draft_recovery"]["status"] == "verified_working_draft"
        assert not recovered["saved"]
        assert recovered["tour_fingerprint"] == pending["tour_fingerprint"]
        assert recovered["checkpoint_fingerprint"] == pending["checkpoint_fingerprint"]
        saved = _save(base + path)
        assert saved["checkpoint_fingerprint"] == pending["checkpoint_fingerprint"]
    audit = run_cli("audit", destination, *owner)
    assert audit["anchor"] == "not-used" and audit["steps"] == 1
    assert audit["head"] == saved["saved_head_revision_id"]
    assert (
        _capture(destination, owner, audit["head"], [])["advance"]["weekly_rng"]
        == "logical-week.v2"
    )
