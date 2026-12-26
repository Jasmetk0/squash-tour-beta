"""Cross-check two retained v3 benchmark reports against one read-only L5 inspection."""

from math import isfinite

from beta_engine.domain.run_packages import canonical_hash


def _equal(actual, expected, field):
    if type(actual) is not type(expected) or actual != expected:
        raise ValueError(f"FAX report mismatch: {field}")


def _fields(row, expected, section):
    for field, value in expected.items():
        _equal(row.get(field), value, f"{section}.{field}")


def _check_restore(report, finals, target_root):
    integrity = report["integrity"]
    restore = integrity.get("restore_check")
    if not isinstance(restore, dict):
        raise ValueError("Missing isolated Restore evidence")
    _fields(restore, dict(scope="isolated_sqlite_backup", target_revision_id=finals["source_saved_head"],
                          target_root=target_root), "restore_check")
    restored = restore.get("restored_head_id")
    if not restored or restored in (integrity["final_head_id"], restore["target_revision_id"]):
        raise ValueError("Expected a distinct Restore revision")
    root = restore.get("restored_head_root")
    if not isinstance(root, str) or len(root) != 64 or root in (target_root, integrity["final_head_root"]):
        raise ValueError("Expected a distinct Restore root")
    for row, key in ((restore, "copy_s"), (restore, "restore_s"), (report["totals"], "cold_reopen_s"),
                     (report["totals"], "audit_checkpoint_s")):
        value = row.get(key)
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            raise ValueError(f"Missing or invalid timing: {key}")


def _check_counts(report, inspection):
    drawn, confirmed, played = inspection["ordinary"]
    total = played + len(inspection["finals"]["played_match_ids"])
    _fields(report["sporting_counts"], dict(
        ordinary_editions_drawn=drawn, ordinary_editions_confirmed=confirmed,
        ordinary_matches_played=played, ordinary_editions_insufficient=[],
        finals_editions_drawn=1, finals_editions_confirmed=1, finals_matches_played=15,
        persisted_matches_played=total, total_matches_played=total,
    ), "sporting_counts")
    _equal(report["finals"], inspection["finals"], "finals")
    state = report["integrity"]
    digest = canonical_hash(dict(
        final_head_root=state["final_head_root"],
        final_ranking_fingerprint=state["final_ranking_fingerprint"],
        ordinary_editions_drawn=drawn, ordinary_editions_confirmed=confirmed,
        persisted_matches_played=total, finals=inspection["finals"],
    ))
    _equal(report["saved_state_digest"], digest, "saved_state_digest")


def _check_stage(report, inspection, *, position, head, ranking, target_root):
    season, week, ordinal = position
    _equal(report["schema_version"], "fax_v03_full_season_benchmark.v3", "schema")
    _fields(report["config"], dict(
        players=1040, seed=2030001, start_year=2030, weeks_per_season=61, offset=37,
        native_finals=True, owned_editions=76, weekly_rng="sport-rng.v3",
        numerics="sport-math.v3.candidate.1", open_next_season=True, target_ordinal=ordinal,
        portfolio_fingerprint=inspection["portfolio_fingerprint"],
    ), "config")
    if report["config"].get("cohort_target") is not None or report["config"].get("chronological_closure"):
        raise ValueError("Unexpected FAX benchmark options")
    state = report["integrity"]
    _fields(state["final_week"], dict(season_index=season, week=week), "final_week")
    _fields(state, dict(final_head_id=head[0], final_head_root=head[1],
                        final_ranking_fingerprint=ranking), "integrity")
    _check_counts(report, inspection)
    _check_restore(report, inspection["finals"], target_root)


def check_reports(rt, inspection, closing, opening):
    """Only for the frozen reference. W61 is a rest week with one transition Save."""
    _equal(inspection["scope"], "one-reference-season-and-rollover", "scope")
    _equal(inspection["week"], (2, 1), "week")
    parent = (rt.header["parent_revision_id"], rt.header["parent_root"])
    steps = rt.header["steps"]
    _equal(len(steps), 1, "rollover step count")
    command = rt.store.get_json(steps[0])["command"]
    _fields(command, dict(action="season-transition", command_id="season-transition-o121",
                          expected_saved_head=parent[0]), "rollover")
    target = inspection["finals"]["source_saved_head"]
    ancestors = dict(rt.ancestors())
    if not target or target not in ancestors or target in (parent[0], rt.head_id):
        raise ValueError("Missing pre-Finals ancestor")
    _check_stage(closing, inspection, position=(1, 61, 121), head=parent,
                 ranking=inspection["closing_ranking"], target_root=ancestors[target])
    _check_stage(opening, inspection, position=(2, 1, 122), head=(rt.head_id, rt.head_root),
                 ranking=inspection["ranking"], target_root=ancestors[target])
    return {"closing_head": parent[0], "closing_root": parent[1],
            "restore_target": target, "restore_target_root": ancestors[target]}
