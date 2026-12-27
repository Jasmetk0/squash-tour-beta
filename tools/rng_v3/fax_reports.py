"""Cross-check two retained v3 benchmark reports against one read-only L5 inspection."""

from dataclasses import dataclass
from math import isfinite

from beta_engine.domain.run_packages import canonical_hash


@dataclass(frozen=True)
class _Stage:
    position: tuple[int, int, int]
    head: tuple[str, str]
    ranking: str


def _equal(actual, expected, field):
    if type(actual) is not type(expected) or actual != expected:
        raise ValueError(f"FAX report mismatch: {field}")


def _fields(row, expected, section):
    for field, value in expected.items():
        _equal(row.get(field), value, f"{section}.{field}")


def _expected_restore(rt, head, target, target_root):
    """Derive the backup's expected Saved root, without opening a second runtime."""
    from beta_engine.experiment_gen2.l5store import digest_text
    from beta_engine.experiment_gen2.ledger import u_text

    source = rt.store.read_header(rt.run_id, *head)
    original = rt.store.read_header(rt.run_id, target, target_root)
    number = int(head[0].removeprefix("rev-"))
    revision = f"rev-restore-{number + 1:06d}"
    header = dict(original, revision_id=revision, branch_id=rt.pointer_id, sequence=source["sequence"] + 1,
                  parent_revision_id=head[0], parent_root=head[1], kind="branch_restore_saved_revision",
                  steps=[], change_summary=dict(previous_head_revision_id=head[0], target_saved_revision_id=target))
    header.pop("fork", None)
    return dict(scope="isolated_sqlite_backup", target_revision_id=target, target_root=target_root,
                restored_head_id=revision, restored_head_root=digest_text(u_text(header)))


def _valid_timing(value):
    if type(value) not in (int, float):
        return False
    return isfinite(value) and value >= 0


def _check_restore(report, expected):
    integrity = report["integrity"]
    restore = integrity.get("restore_check")
    if not isinstance(restore, dict):
        raise ValueError("Missing isolated Restore evidence")
    _fields(restore, expected, "restore_check")
    for row, key in ((restore, "copy_s"), (restore, "restore_s"), (report["totals"], "cold_reopen_s"),
                     (report["totals"], "audit_checkpoint_s")):
        if not _valid_timing(row.get(key)):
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
    _equal(canonical_hash(report["finals"]), canonical_hash(inspection["finals"]), "finals")
    state = report["integrity"]
    digest = canonical_hash(dict(
        final_head_root=state["final_head_root"],
        final_ranking_fingerprint=state["final_ranking_fingerprint"],
        ordinary_editions_drawn=drawn, ordinary_editions_confirmed=confirmed,
        persisted_matches_played=total, finals=inspection["finals"],
    ))
    _equal(report["saved_state_digest"], digest, "saved_state_digest")


def _check_stage(report, inspection, stage, recovery):
    season, week, ordinal = stage.position
    _equal(report["schema_version"], "fax_v03_full_season_benchmark.v3", "schema")
    config = report["config"]
    _fields(config, dict(
        players=1040, seed=2030001, start_year=2030, weeks_per_season=61, offset=37,
        native_finals=True, owned_editions=76, weekly_rng="sport-rng.v3",
        numerics="sport-math.v3.candidate.1", open_next_season=True, target_ordinal=ordinal,
        portfolio_fingerprint=inspection["portfolio_fingerprint"],
    ), "config")
    if config.get("cohort_target") is not None:
        raise ValueError("Unexpected FAX benchmark cohort target")
    if config.get("chronological_closure"):
        raise ValueError("Unexpected FAX benchmark chronological closure")
    state = report["integrity"]
    _fields(state["final_week"], dict(season_index=season, week=week), "final_week")
    head_id, head_root = stage.head
    _fields(state, dict(final_head_id=head_id, final_head_root=head_root,
                        final_ranking_fingerprint=stage.ranking), "integrity")
    _check_counts(report, inspection)
    _check_restore(report, recovery)


def _rollover_parent(rt):
    parent = (rt.header["parent_revision_id"], rt.header["parent_root"])
    steps = rt.header["steps"]
    _equal(len(steps), 1, "rollover step count")
    command = rt.store.get_json(steps[0])["command"]
    _fields(command, dict(action="season-transition", command_id="season-transition-o121",
                          expected_saved_head=parent[0]), "rollover")
    return parent


def check_reports(rt, inspection, closing, opening):
    """Only for the frozen reference. W61 is a rest week with one transition Save."""
    _equal(inspection["scope"], "one-reference-season-and-rollover", "scope")
    _equal(inspection["week"], (2, 1), "week")
    parent = _rollover_parent(rt)
    current = (rt.head_id, rt.head_root)
    lineage = rt.ancestors()
    _equal(lineage[:2], [current, parent], "rollover lineage")
    # Only the history strictly before the closing Save can supply the Finals source.
    older_roots = dict(lineage[2:])
    target = inspection["finals"]["source_saved_head"]
    if not target:
        raise ValueError("Missing pre-Finals ancestor")
    target_root = older_roots.get(target)
    if target_root is None:
        raise ValueError("Missing pre-Finals ancestor")

    closing_stage = _Stage((1, 61, 121), parent, inspection["closing_ranking"])
    opening_stage = _Stage((2, 1, 122), current, inspection["ranking"])
    for report, stage in ((closing, closing_stage), (opening, opening_stage)):
        recovery = _expected_restore(rt, stage.head, target, target_root)
        _check_stage(report, inspection, stage, recovery)
    return {"closing_head": parent[0], "closing_root": parent[1],
            "restore_target": target, "restore_target_root": target_root}
