"""Migration and process selection for the internal native Tour runtime."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from beta_engine.experiment_gen2 import performance_profile


def configure_internal_runtime():
    """Initialize the supported L5 profile before importing the ledger runtime."""
    # First, because the settings below and every later module read the switches it fills in.
    performance_profile.apply(os.environ)
    for name in tuple(os.environ):
        if name.startswith("G2_"):
            del os.environ[name]
    # Gen II selects its encoder only by its own switch, read below.
    os.environ.pop("SQUASH_COMPILED_CANONICAL", None)
    os.environ.update(G2_L5="1", G2_INCR="1", G2_SHARE="1", G2_K27="1")
    # Internal Gen II only. An explicit rollback applies to serve, audit and
    # migration. Unrecognized values conservatively use the full serializer.
    if os.environ.get("SQUASH_GEN2_SERIAL_RESULT_BYTES", "1") == "1":
        os.environ["G2_SERIAL_RESULT_BYTES"] = "1"
    requested = os.environ.get("SQUASH_GEN2_CPP_CANONICAL")
    if requested in {"on", "verify"}:
        os.environ["G2_CPP_CANONICAL"] = requested


def _read_only(path):
    return sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)


def check_store(path, run_id, branch_id):
    """Reject foreign or stock databases before opening a writable L5 connection."""
    from beta_engine.experiment_gen2.l5store import FORMAT_L5, is_native_fork_header

    with closing(_read_only(path)) as db:
        try:
            meta = dict(db.execute("SELECT key, value FROM l5_meta"))
            branch = db.execute(
                "SELECT r.header FROM l5_branches b JOIN l5_revisions r "
                "ON r.revision_id=b.head_revision_id AND r.root=b.head_root "
                "AND r.branch_id=b.branch_id WHERE b.branch_id=?",
                (branch_id,),
            ).fetchone()
        except sqlite3.DatabaseError as exc:
            raise ValueError("Gen II requires a separately migrated L5 database") from exc
    if meta.get("format") != FORMAT_L5 or meta.get("run_id") != run_id or branch is None:
        raise ValueError("Gen II database does not own the selected Run and Branch")
    header = json.loads(branch[0])
    if is_native_fork_header(header):
        raise ValueError("Native fork migration needs its dedicated internal draft reader")
    return header


def plan_migration(source, *, run_id):
    """Inspect one consistent stock copy without publishing a target database."""
    configure_internal_runtime()
    from beta_engine.experiment_gen2.migration_plan import inspect_snapshot

    source = source.resolve(strict=True)
    with TemporaryDirectory(prefix="squash-gen2-plan-") as temp:
        snapshot = Path(temp) / "source.sqlite"
        with closing(_read_only(source)) as original, closing(sqlite3.connect(snapshot)) as copy:
            original.backup(copy)
        return inspect_snapshot(snapshot, run_id)


def migrate(source, target, *, run_id, branch_id, expected_head, saved_draw_events=()):
    """Copy one clean, named native Saved head and publish only verified output."""
    configure_internal_runtime()
    from beta_engine.api.deps import build_runtime
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.migration_plan import saved_calendar_blockers
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, migrate_from_l2

    source = source.resolve(strict=True)
    target = target.absolute()
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    with TemporaryDirectory(prefix="squash-gen2-", dir=target.parent) as temp:
        temp = Path(temp)
        snapshot = temp / "source.sqlite"
        with closing(_read_only(source)) as original, closing(sqlite3.connect(snapshot)) as copy:
            original.backup(copy)
            row = copy.execute(
                "SELECT b.saved_head_revision_id, d.base_revision_id, d.status, d.change_count, "
                "r.payload_schema_version, r.branch_id "
                "FROM run_branches b JOIN branch_working_drafts d "
                "ON b.run_id=d.run_id AND b.branch_id=d.branch_id "
                "JOIN branch_saved_revisions r ON r.run_id=b.run_id AND r.revision_id=b.saved_head_revision_id "
                "WHERE b.run_id=? AND b.branch_id=?",
                (run_id, branch_id),
            ).fetchone()
        if row is None or row[:4] != (expected_head, expected_head, "clean", 0):
            raise ValueError("Migration requires the exact clean Saved Run/Branch head")
        from beta_engine.infrastructure.db.native_fork_runtime_state import SAVED_SCHEMA

        # Do not pay for a whole L2 import of an unsupported stock native-fork
        # overlay, nor reinterpret shared source ownership as this Branch.
        if row[4] == SAVED_SCHEMA:
            raise ValueError("Stock native fork overlay requires a Gen II migration adapter")
        if row[5] != branch_id:
            raise ValueError("Migration requires a Saved HEAD owned by the selected Branch")

        stock = build_runtime(database_url="sqlite:///" + snapshot.as_posix())
        try:
            view = CalendarTourService(stock.repository).inspect(run_id=run_id, branch_id=branch_id)
            saved = stock.repository.get_branch_saved_revision(revision_id=expected_head)
            incompatible = saved_calendar_blockers(saved.payload, run_id=run_id, branch_id=branch_id)
        finally:
            # Release pooled handles before importing or deleting the disposable Windows snapshot.
            stock.repository._engine.dispose()
        if not view["saved"] or view["saved_head_revision_id"] != expected_head:
            raise ValueError("Migration requires the exact clean Saved Tour and sporting state")
        if incompatible:
            # The source stays untouched. Never carry an unplayable date into a
            # new store silently, and never clamp, drop or rescale it (Master 6.11).
            raise ValueError("Migration found Saved Calendar events outside the Run calendar: "
                             + ", ".join(sorted(incompatible)))

        l2, candidate = temp / "import.sqlite", temp / "gen2.sqlite"
        with closing(L2Store(l2, create=True, compress=True)) as store:
            imported = import_run_l2(snapshot, store, run_id=run_id)
        if imported["heads"].get(branch_id) != expected_head:
            raise ValueError("Gen II import did not reproduce the selected Saved head")
        evidence = migrate_from_l2(l2, candidate, run_id=run_id, branch_id=branch_id,
                                   semantic=True, saved_draw_events=saved_draw_events)
        with closing(L5Store(candidate, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch_id, semantic=True)) as runtime:
                if runtime.head_id != expected_head or runtime.pending:
                    raise ValueError("Migrated database did not open at the clean Saved head")
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Migrated database failed the SQLite integrity check")
        # A same-filesystem link publishes the complete database without replacing
        # any file, even if a concurrent process created the destination meanwhile.
        os.link(candidate, target)
    return evidence


def _open_private_report(parser, path):
    try:
        # Keep full career JSON off stdout, including when a runner captures it.
        return open(path, "x", encoding="utf-8",
                    opener=lambda name, flags: os.open(name, flags, 0o600))
    except OSError:
        parser.error("--report-file must be a new writable local file")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)

    new = subcommands.add_parser("create", help="Review or confirm a new native L5 custom Tour.")
    new.add_argument("database", type=Path)
    new.add_argument("--name", required=True)
    new.add_argument("--world", required=True)
    new.add_argument("--seed", type=int, required=True)
    new.add_argument("--players", type=int, required=True)
    new.add_argument("--weeks", type=int, default=52)
    new.add_argument("--offset", type=int, default=1)
    new.add_argument("--year", type=int, default=2000)
    new.add_argument("--seasons", type=int, default=2)
    new.add_argument("--edition-package", type=Path, help="Review one custom Main or synthetic Q/Main Edition Package JSON.")
    new.add_argument(
        "--weekly-rng", "--experimental-weekly-rng",
        choices=("logical-week.v2", "checkpoint.v1"), default="logical-week.v2",
        help="Weekly development for new Tours. checkpoint.v1 is for legacy reference runs.",
    )
    new.add_argument(
        "--experimental-entry-result", choices=("entry_portfolio_result.v2",), default=None,
        help="Experimental: do not repeat the Entry lists of drawn Editions in later decisions. New Tours only.",
    )
    new.add_argument("--confirm", metavar="PREVIEW_FINGERPRINT")

    empty = subcommands.add_parser("create-empty", help="Review or confirm a name-only native L5 Run.")
    empty.add_argument("database", type=Path)
    empty.add_argument("--name", required=True)
    empty.add_argument("--confirm", metavar="PREVIEW_FINGERPRINT")

    exp_arch = subcommands.add_parser("export-archive", help="Preview or write a portable Gen II archive (.sqg2).")
    exp_arch.add_argument("database", type=Path)
    exp_arch.add_argument("output", type=Path, nargs="?")
    exp_arch.add_argument("--mode", choices=("full_run", "custom_branches", "compact_snapshot"), default="full_run")
    exp_arch.add_argument("--branch", action="append", dest="branches", default=None)
    exp_arch.add_argument("--display-name", default=None)
    exp_arch.add_argument("--profile-key", default=None)
    exp_arch.add_argument("--confirm-digest", metavar="ARCHIVE_DIGEST", default=None)

    val_arch = subcommands.add_parser("validate-archive", help="Deeply validate a portable Gen II archive in isolation.")
    val_arch.add_argument("archive", type=Path)

    imp_arch = subcommands.add_parser("import-archive", help="Preview or atomically import a portable Gen II archive.")
    imp_arch.add_argument("archive", type=Path)
    imp_arch.add_argument("target", type=Path, nargs="?")
    imp_arch.add_argument("--confirm-digest", metavar="ARCHIVE_DIGEST", default=None)

    copy = subcommands.add_parser("migrate", help="Migrate one clean Saved head into a separate SQLite file.")
    copy.add_argument("source", type=Path)
    copy.add_argument("target", type=Path)
    copy.add_argument("--run", required=True)
    copy.add_argument("--branch", required=True)
    copy.add_argument("--saved-head", required=True)
    copy.add_argument("--saved-draw", action="append", nargs=2, metavar=("SEASON", "EVENT"),
                      help="Authenticate an existing FAX Saved Draw at migration. Repeat for each due event.")

    plan = subcommands.add_parser("plan-migration", help="Inspect stock Run migration boundaries without publishing.")
    plan.add_argument("source", type=Path)
    plan.add_argument("--run", required=True)

    stage_fork = subcommands.add_parser("stage-fork-inputs", help="Stage exact stock fork inputs; NOT a playable migration.")
    stage_fork.add_argument("source", type=Path)
    stage_fork.add_argument("target", type=Path)
    inspect_fork = subcommands.add_parser("inspect-fork-inputs", help="Read an externally anchored, unplayable fork input bundle.")
    inspect_fork.add_argument("database", type=Path)
    inspect_fork.add_argument("--root", required=True)
    prepare_fork = subcommands.add_parser("prepare-staged-fork", help="Prepare one next-match from staged v2/v3 inputs; never persist.")
    prepare_fork.add_argument("database", type=Path)
    prepare_fork.add_argument("--root", required=True)
    prepare_fork.add_argument("--command-file", type=Path, required=True)
    prepare_fork.add_argument("--report-file", type=Path, required=True, help="New local file for the private JSON report.")
    for command in (stage_fork, inspect_fork, prepare_fork):
        command.add_argument("--run", required=True)
        command.add_argument("--branch", required=True)
        command.add_argument("--saved-head", required=True)
        command.add_argument("--source-content-hash", required=True)

    activate_draft = subcommands.add_parser("activate-native-fork-draft", help="Activate one disposable staged copy; no product Save or serve.")
    inspect_draft = subcommands.add_parser("inspect-native-fork-draft", help="Cold replay a pinned native Working Draft.")
    execute_draft = subcommands.add_parser("execute-native-fork-draft", help="Persist one explicitly confirmed next-match in a native Working Draft.")
    save_draft = subcommands.add_parser("save-native-fork-draft", help="Atomically publish one native Saved successor and audit.")
    inspect_saved = subcommands.add_parser("inspect-native-fork-saved", help="Read-only replay of one pinned native Saved successor.")
    preview_restore = subcommands.add_parser("preview-native-fork-restore", help="Review exact anchored native Restore.")
    restore_saved = subcommands.add_parser("restore-native-fork-saved", help="Append one confirmed native Restore and safety checkpoint.")
    inspect_restored = subcommands.add_parser("inspect-native-fork-restored", help="Cold replay native Restore and prior Saved successor.")
    for command in (activate_draft, inspect_draft, execute_draft, save_draft, inspect_saved, preview_restore, restore_saved, inspect_restored):
        command.add_argument("database", type=Path)
        command.add_argument("--root", required=True)
        command.add_argument("--run", required=True)
        command.add_argument("--branch", required=True)
        command.add_argument("--saved-head", required=True)
        command.add_argument("--source-content-hash", required=True)
    for command in (inspect_draft, execute_draft, save_draft):
        command.add_argument("--expected-tail", required=True)
    execute_draft.add_argument("--command-file", type=Path, required=True)
    for command in (inspect_draft, execute_draft):
        command.add_argument("--report-file", type=Path, required=True, help="New local file for the private JSON report.")
    save_draft.add_argument("--expected-draft-version", type=int, required=True)
    save_draft.add_argument("--expected-tour-fingerprint", required=True)
    save_draft.add_argument("--expected-viewer-branch-id", required=True)
    save_draft.add_argument("--revision-id", required=True)
    save_draft.add_argument("--audit-event-id", required=True)
    for command in (inspect_saved, inspect_restored):
        command.add_argument("--new-saved-head", required=True)
        command.add_argument("--expected-saved-root", required=True)
    for command in (preview_restore, restore_saved):
        command.add_argument("--current-saved-head", required=True)
        command.add_argument("--current-saved-root", required=True)
        command.add_argument("--target-saved-head", required=True)
    restore_saved.add_argument("--expected-draft-version", type=int, required=True)
    restore_saved.add_argument("--expected-current-viewer-branch-id", required=True)
    restore_saved.add_argument("--restore-revision-id", required=True)
    restore_saved.add_argument("--checkpoint-id", required=True)
    restore_saved.add_argument("--audit-event-id", required=True)
    restore_saved.add_argument("--explicit-confirmation", action="store_true", required=True)

    inspect_chain = subcommands.add_parser("inspect-native-chain", help="Cold replay a pinned native continuation chain.")
    prepare_chain = subcommands.add_parser("prepare-native-chain-next-match", help="Prepare next-match after anchored Restore.")
    execute_chain = subcommands.add_parser("execute-native-chain-next-match", help="Persist a confirmed next-match after Restore.")
    prepare_slot = subcommands.add_parser("prepare-native-chain-next-slot", help="Prepare a reviewed native slot batch.")
    execute_slot = subcommands.add_parser("execute-native-chain-next-slot", help="Confirm a reviewed native slot batch.")
    prepare_week = subcommands.add_parser("prepare-native-chain-week-command", help="Prepare reviewed result confirmation or week transition.")
    execute_week = subcommands.add_parser("execute-native-chain-week-command", help="Persist reviewed result confirmation or week transition.")
    save_chain = subcommands.add_parser("save-native-chain-draft", help="Save a confirmed continuation after Restore.")
    preview_chain_restore = subcommands.add_parser("preview-native-chain-restore", help="Review a verified earlier native Saved ancestor.")
    chain_restore = subcommands.add_parser("restore-native-chain", help="Append a confirmed native chain Restore.")
    for command in (inspect_chain, prepare_chain, execute_chain, prepare_slot, execute_slot, prepare_week, execute_week, save_chain, preview_chain_restore, chain_restore):
        command.add_argument("database", type=Path)
        for option in ("root", "run", "branch", "saved-head", "source-content-hash",
                       "current-saved-head", "current-saved-root"):
            command.add_argument("--" + option, required=True)
        command.add_argument("--report-file", type=Path, required=True, help="New local file for the private JSON report.")
    for command in (inspect_chain, execute_chain, execute_slot, execute_week, save_chain):
        command.add_argument("--expected-tail", required=True)
    for command in (prepare_chain, prepare_slot, prepare_week):
        command.add_argument("--expected-tail", default="0" * 64)
    for command in (prepare_chain, execute_chain, prepare_slot, execute_slot, prepare_week, execute_week):
        command.add_argument("--command-file", type=Path, required=True)
    save_chain.add_argument("--expected-draft-version", type=int, required=True)
    for option in ("expected-tour-fingerprint", "expected-viewer-branch-id", "revision-id", "audit-event-id"):
        save_chain.add_argument("--" + option, required=True)

    for command in (preview_chain_restore, chain_restore):
        command.add_argument("--target-saved-head", required=True)
    chain_restore.add_argument("--expected-draft-version", type=int, required=True)
    for option in ("expected-current-viewer-branch-id", "restore-revision-id", "checkpoint-id", "audit-event-id"):
        chain_restore.add_argument("--" + option, required=True)
    chain_restore.add_argument("--explicit-confirmation", action="store_true", required=True)

    serve_fork = subcommands.add_parser("serve-native-fork", help="Serve one externally pinned typed native fork, API-only.")
    serve_fork.add_argument("database", type=Path)
    for option in ("root", "run", "branch", "saved-head", "source-content-hash",
                   "current-saved-head", "current-saved-root", "expected-tail"):
        serve_fork.add_argument("--" + option, required=True)
    serve_fork.add_argument("--port", type=int, required=True)

    audit = subcommands.add_parser("audit", help="Replay committed Gen II commands from the initial L5 revision.")
    audit.add_argument("database", type=Path)
    audit.add_argument("--run", required=True)
    audit.add_argument("--branch", required=True)
    audit.add_argument("--workers", type=int, default=1, help="Replay consecutive segments in up to this many processes.")

    serve = subcommands.add_parser("serve", help="Open the internal Admin server. Gen II is preferred.")
    serve.add_argument("database", type=Path)
    serve.add_argument("--engine", choices=("gen2", "gen1"), default="gen2")
    serve.add_argument("--run")
    serve.add_argument("--branch")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--web", action="store_true", help="Serve the built active Admin for this loopback Gen II process")

    reviewed_fax = subcommands.add_parser(
        "serve-reviewed-fax-w3", help="Opt in to shared local Admin routes for a reviewed W3 pilot copy.",
    )
    reviewed_fax.add_argument("database", type=Path)
    reviewed_fax.add_argument("--review", type=Path, required=True)
    reviewed_fax.add_argument("--port", type=int, required=True)

    managed = subcommands.add_parser("serve-managed", help="Opt in to the local native Gen II career catalogue.")
    managed.add_argument("root", type=Path, help="Private directory reserved for managed Gen II careers")
    managed.add_argument("--port", type=int, default=8000)
    managed.add_argument("--api-only", action="store_true", help="Start without serving the trusted local Admin build")

    args = parser.parse_args()
    try:
        performance_profile.check(os.environ)
    except ValueError as exc:
        parser.error(str(exc))
    if args.action == "serve-managed":
        if os.environ.get("SQUASH_GEN1_DATABASE_URL") or os.environ.get("SQUASH_GEN2_READ_V2") == "1":
            parser.error("Managed Admin cannot share a stock database or the isolated ActiveRead process")
        configure_internal_runtime()
        import uvicorn

        from beta_engine.api.gen2_managed_admin import create_managed_admin_app
        from beta_engine.experiment_gen2.managed_registry import ManagedRegistryError

        dist = None if args.api_only else Path(__file__).resolve().parents[3] / "web" / "dist"
        try:
            app = create_managed_admin_app(args.root, port=args.port, dist=dist)
        except (ValueError, OSError, ManagedRegistryError) as exc:
            parser.error(str(exc))
        if dist is not None:
            print(f"Gen II managed Admin http://127.0.0.1:{args.port}/admin/runs/new", flush=True)
        print(performance_profile.summary(os.environ), flush=True)
        uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1, proxy_headers=False, access_log=False)
        return
    if args.action == "create-empty":
        configure_internal_runtime()
        from beta_engine.experiment_gen2.native_empty import create_empty

        try:
            result = create_empty(args.database, name=args.name, confirmation=args.confirm)
        except (ValueError, KeyError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return

    if args.action == "create":
        configure_internal_runtime()
        from beta_engine.domain.calendar.run_calendar import RunCalendar
        from beta_engine.application.run_calendar_initial_pool_preview_service import (
            RunCalendarInitialPoolPreviewRequest,
        )
        from beta_engine.domain.run_packages import CanonicalPackageDocument
        from beta_engine.experiment_gen2.native_creation import create

        try:
            edition_package = (
                CanonicalPackageDocument.model_validate_json(args.edition_package.read_bytes())
                if args.edition_package is not None else None
            )
            result = create(
                args.database, name=args.name, confirmation=args.confirm, edition_package=edition_package,
                weekly_rng=None if args.weekly_rng == "checkpoint.v1" else args.weekly_rng,
                entry_result_format=args.experimental_entry_result,
                clock=RunCalendar(args.weeks, args.offset, args.year, args.seasons),
                generation=RunCalendarInitialPoolPreviewRequest(
                    world_package_id=args.world, seed=args.seed, target_pool_size=args.players),
            )
        except FileExistsError as exc:
            parser.error(f"Choose an unused database path. Existing file: {exc}")
        except (KeyError, ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return
    if args.action == "plan-migration":
        print(json.dumps(plan_migration(args.source, run_id=args.run), indent=2))
        return
    if args.action == "migrate":
        report = migrate(args.source, args.target, run_id=args.run,
                         branch_id=args.branch, expected_head=args.saved_head,
                         saved_draw_events=args.saved_draw or ())
        print(json.dumps(report, indent=2))
        return

    if args.action in {"stage-fork-inputs", "inspect-fork-inputs", "prepare-staged-fork"}:
        configure_internal_runtime()
        from beta_engine.domain.run_packages import canonical_hash
        from beta_engine.experiment_gen2.native_fork_staging import (
            stage_stock_fork, open_staged_fork, prepare_staged_next_match,
        )

        scope = {"run_id": args.run, "branch_id": args.branch, "expected_head": args.saved_head,
                 "expected_content_hash": args.source_content_hash}
        if args.action == "stage-fork-inputs":
            print(json.dumps(stage_stock_fork(args.source, args.target, **scope), indent=2))
        elif args.action == "prepare-staged-fork":
            with _open_private_report(parser, args.report_file) as output:
                report = prepare_staged_next_match(
                    args.database, args.command_file.read_text(encoding="utf-8"), expected_root=args.root, **scope,
                )
                json.dump(report, output, indent=2)
        else:
            view = open_staged_fork(args.database, expected_root=args.root, **scope)
            print(json.dumps({"playable": False, "checkpoint_fingerprint": view.fingerprint,
                              "matches": [{"match_id": m.match_id, "branch_id": m.branch_id,
                                           "content_hash": canonical_hash(m.model_dump(mode="json"))}
                                          for m in view.played_continuations]}, indent=2))
        return

    if args.action in {"activate-native-fork-draft", "inspect-native-fork-draft", "execute-native-fork-draft"}:
        configure_internal_runtime()
        from beta_engine.experiment_gen2.native_fork_draft import (
            activate_native_fork_draft, inspect_native_fork_draft, execute_native_fork_draft,
        )
        scope = {"run_id": args.run, "branch_id": args.branch, "expected_head": args.saved_head,
                 "expected_content_hash": args.source_content_hash, "expected_root": args.root}
        if args.action == "activate-native-fork-draft":
            print(json.dumps(activate_native_fork_draft(args.database, **scope), indent=2))
            return
        with _open_private_report(parser, args.report_file) as output:
            if args.action == "inspect-native-fork-draft":
                report = inspect_native_fork_draft(args.database, expected_tail=args.expected_tail, **scope)
            else:
                report = execute_native_fork_draft(args.database, args.command_file.read_text(encoding="utf-8"),
                                                   expected_tail=args.expected_tail, **scope)
            json.dump(report, output, indent=2)
        return

    if args.action in {"save-native-fork-draft", "inspect-native-fork-saved"}:
        configure_internal_runtime()
        from beta_engine.experiment_gen2.native_fork_saved import save_native_fork_draft, inspect_native_fork_saved
        scope = {"run_id": args.run, "branch_id": args.branch, "expected_head": args.saved_head,
                 "expected_content_hash": args.source_content_hash, "expected_root": args.root}
        if args.action == "save-native-fork-draft":
            report = save_native_fork_draft(
                args.database, expected_tail=args.expected_tail, expected_draft_version=args.expected_draft_version,
                expected_tour_fingerprint=args.expected_tour_fingerprint,
                expected_viewer_branch_id=args.expected_viewer_branch_id,
                revision_id=args.revision_id, audit_event_id=args.audit_event_id, **scope)
        else:
            report = inspect_native_fork_saved(args.database, expected_saved_head=args.new_saved_head,
                                               expected_saved_root=args.expected_saved_root, **scope)
        print(json.dumps(report, indent=2))
        return

    if args.action in {"preview-native-fork-restore", "restore-native-fork-saved", "inspect-native-fork-restored"}:
        configure_internal_runtime()
        from beta_engine.experiment_gen2.native_fork_restore import (
            preview_native_fork_restore, restore_native_fork_saved, inspect_native_fork_restored,
        )
        scope = {"run_id": args.run, "branch_id": args.branch, "expected_head": args.saved_head,
                 "expected_content_hash": args.source_content_hash, "expected_root": args.root}
        if args.action == "inspect-native-fork-restored":
            report = inspect_native_fork_restored(args.database, expected_saved_head=args.new_saved_head,
                                                  expected_saved_root=args.expected_saved_root, **scope)
        else:
            review = {"expected_current_head": args.current_saved_head, "expected_current_root": args.current_saved_root,
                      "target_saved_head": args.target_saved_head, **scope}
            if args.action == "preview-native-fork-restore":
                report = preview_native_fork_restore(args.database, **review)
            else:
                report = restore_native_fork_saved(
                    args.database, expected_draft_version=args.expected_draft_version,
                    expected_current_viewer_branch_id=args.expected_current_viewer_branch_id,
                    explicit_confirmation=args.explicit_confirmation, restore_revision_id=args.restore_revision_id,
                    checkpoint_id=args.checkpoint_id, audit_event_id=args.audit_event_id, **review)
        print(json.dumps(report, indent=2))
        return

    if args.action in {"inspect-native-chain", "prepare-native-chain-next-match",
                       "execute-native-chain-next-match", "save-native-chain-draft",
                       "prepare-native-chain-next-slot", "execute-native-chain-next-slot",
                       "prepare-native-chain-week-command", "execute-native-chain-week-command",
                       "preview-native-chain-restore", "restore-native-chain"}:
        configure_internal_runtime()
        from beta_engine.experiment_gen2.native_fork_chain import (
            inspect_native_chain, prepare_native_chain_next_match,
            execute_native_chain_next_match, save_native_chain_draft,
            prepare_native_chain_next_slot, execute_native_chain_next_slot,
            prepare_native_chain_week_command, execute_native_chain_week_command,
            preview_native_chain_restore, restore_native_chain,
        )
        scope = {"run_id": args.run, "branch_id": args.branch, "expected_head": args.saved_head,
                 "expected_content_hash": args.source_content_hash, "expected_root": args.root,
                 "expected_current_head": args.current_saved_head, "expected_current_root": args.current_saved_root}
        with _open_private_report(parser, args.report_file) as output:
            if args.action == "inspect-native-chain":
                report = inspect_native_chain(args.database, expected_tail=args.expected_tail, **scope)
            elif args.action == "prepare-native-chain-next-match":
                report = prepare_native_chain_next_match(args.database, args.command_file.read_text(encoding="utf-8"),
                                                          expected_tail=args.expected_tail, **scope)
            elif args.action == "execute-native-chain-next-match":
                report = execute_native_chain_next_match(args.database, args.command_file.read_text(encoding="utf-8"),
                                                         expected_tail=args.expected_tail, **scope)
            elif args.action == "prepare-native-chain-next-slot":
                report = prepare_native_chain_next_slot(args.database, args.command_file.read_text(encoding="utf-8"),
                                                          expected_tail=args.expected_tail, **scope)
            elif args.action == "execute-native-chain-next-slot":
                report = execute_native_chain_next_slot(args.database, args.command_file.read_text(encoding="utf-8"),
                                                        expected_tail=args.expected_tail, **scope)
            elif args.action == "prepare-native-chain-week-command":
                report = prepare_native_chain_week_command(args.database, args.command_file.read_text(encoding="utf-8"),
                                                          expected_tail=args.expected_tail, **scope)
            elif args.action == "execute-native-chain-week-command":
                report = execute_native_chain_week_command(args.database, args.command_file.read_text(encoding="utf-8"),
                                                           expected_tail=args.expected_tail, **scope)
            elif args.action == "preview-native-chain-restore":
                report = preview_native_chain_restore(args.database, target_saved_head=args.target_saved_head, **scope)
            elif args.action == "restore-native-chain":
                report = restore_native_chain(
                    args.database, target_saved_head=args.target_saved_head,
                    expected_draft_version=args.expected_draft_version,
                    expected_current_viewer_branch_id=args.expected_current_viewer_branch_id,
                    explicit_confirmation=args.explicit_confirmation, restore_revision_id=args.restore_revision_id,
                    checkpoint_id=args.checkpoint_id, audit_event_id=args.audit_event_id, **scope)
            else:
                report = save_native_chain_draft(
                    args.database, expected_tail=args.expected_tail, expected_draft_version=args.expected_draft_version,
                    expected_tour_fingerprint=args.expected_tour_fingerprint,
                    expected_viewer_branch_id=args.expected_viewer_branch_id,
                    revision_id=args.revision_id, audit_event_id=args.audit_event_id, **scope)
            json.dump(report, output, indent=2)
        return

    if args.action == "serve-native-fork":
        configure_internal_runtime()
        from beta_engine.api.gen2_native_fork_admin import create_native_fork_admin_app
        import uvicorn

        app = create_native_fork_admin_app(
            args.database, run_id=args.run, branch_id=args.branch, expected_head=args.saved_head,
            expected_content_hash=args.source_content_hash, expected_root=args.root,
            expected_current_head=args.current_saved_head, expected_current_root=args.current_saved_root,
            expected_tail=args.expected_tail, port=args.port,
            capability=os.environ.get("SQUASH_NATIVE_FORK_ADMIN_CAPABILITY"))
        uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1, proxy_headers=False, access_log=False)
        return

    if args.action == "serve-reviewed-fax-w3":
        if not 1024 <= args.port <= 65535:
            parser.error("Choose an explicit non-privileged loopback port")
        from beta_engine.api.gen2_admin import create_gen2_admin_app
        from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
        import uvicorn

        configure_internal_runtime()
        review = FaxW3AdminReview.model_validate_json(args.review.read_bytes())
        app = create_gen2_admin_app(
            args.database, review.run_id, review.branch_id, fax_w3_review=review,
        )
        uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1, proxy_headers=False, access_log=False)
        return

    if args.action in ("export-archive", "validate-archive", "import-archive"):
        configure_internal_runtime()
        from beta_engine.experiment_gen2.portable_archive import (
            export_compact_snapshot,
            export_custom_archive,
            export_full_archive,
            import_standalone_archive,
            preview_compact_snapshot,
            preview_custom_export,
            preview_full_export,
            validate_archive_file,
        )

        if args.action == "export-archive":
            mode = args.mode
            branches = args.branches or []
            if mode == "full_run":
                preview = preview_full_export(
                    args.database,
                    display_name=args.display_name,
                    profile_key=args.profile_key,
                )
            elif mode == "custom_branches":
                preview = preview_custom_export(
                    args.database,
                    selected_branch_ids=branches,
                    display_name=args.display_name,
                    profile_key=args.profile_key,
                )
            else:
                if len(branches) > 1:
                    parser.error("compact_snapshot accepts at most one --branch")
                preview = preview_compact_snapshot(
                    args.database,
                    branch_id=branches[0] if branches else None,
                    display_name=args.display_name,
                    profile_key=args.profile_key,
                )
            if args.confirm_digest is None:
                print(json.dumps({**preview, "preview_only": True}, indent=2))
                return
            if args.output is None:
                parser.error("export-archive --confirm-digest requires an OUTPUT path")
            if mode == "full_run":
                receipt, _ = export_full_archive(
                    args.database,
                    args.output,
                    expected_branch_heads=preview["expected_branch_heads"],
                    expected_archive_digest=args.confirm_digest,
                    display_name=args.display_name,
                    profile_key=args.profile_key,
                )
            elif mode == "custom_branches":
                receipt, _ = export_custom_archive(
                    args.database,
                    args.output,
                    selected_branch_ids=branches,
                    expected_branch_heads=preview["expected_branch_heads"],
                    expected_archive_digest=args.confirm_digest,
                    display_name=args.display_name,
                    profile_key=args.profile_key,
                )
            else:
                receipt, _ = export_compact_snapshot(
                    args.database,
                    args.output,
                    branch_id=branches[0] if branches else None,
                    expected_branch_heads=preview["expected_branch_heads"],
                    expected_archive_digest=args.confirm_digest,
                    display_name=args.display_name,
                    profile_key=args.profile_key,
                )
            print(json.dumps({**receipt, "preview_only": False}, indent=2))
            return
        if args.action == "validate-archive":
            print(json.dumps(validate_archive_file(args.archive), indent=2))
            return
        if args.confirm_digest is None:
            print(json.dumps({**validate_archive_file(args.archive), "preview_only": True}, indent=2))
            return
        if args.target is None:
            parser.error("import-archive --confirm-digest requires a TARGET SQLite path")
        receipt = import_standalone_archive(
            args.archive,
            args.target,
            expected_archive_digest=args.confirm_digest,
        )
        print(json.dumps({**receipt, "preview_only": False}, indent=2))
        return

    database = args.database.resolve(strict=True)
    if args.action == "audit":
        # The proof of a career does not depend on how the career was played.
        performance_profile.leave_out(os.environ)
        configure_internal_runtime()
        from beta_engine.experiment_gen2.l5audit import replay_audit
        from beta_engine.experiment_gen2.l5store import L5Store

        # A writable handle can checkpoint an existing WAL on last close,
        # even when replay itself only reads. Keep the committed WAL visible.
        stat = database.stat()
        check_store(database, args.run, args.branch)
        reader = L5Store.inspection_reader(str(database), args.run, (stat.st_dev, stat.st_ino))
        with closing(reader) as store:
            print(json.dumps(replay_audit(
                store, args.run, args.branch, from_anchor=False, workers=args.workers), indent=2))
        return

    if args.web and (args.engine != "gen2" or os.environ.get("SQUASH_GEN2_READ_V2") != "1"):
        parser.error("--web requires the internal Gen II server and SQUASH_GEN2_READ_V2=1")
    os.environ["SQUASH_ENGINE_MODE"] = args.engine
    if args.engine == "gen2":
        if not args.run or not args.branch:
            parser.error("Gen II requires --run and --branch.")
        os.environ.pop("SQUASH_GEN1_DATABASE_URL", None)
        os.environ.update(SQUASH_GEN2_DATABASE=str(database), SQUASH_GEN2_RUN_ID=args.run,
                          SQUASH_GEN2_BRANCH_ID=args.branch)
    else:
        with closing(_read_only(database)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='l5_meta'").fetchone():
                parser.error("Gen I needs the original Run database. Choose it with --engine gen1.")
        os.environ["SQUASH_GEN1_DATABASE_URL"] = "sqlite:///" + database.as_posix()

    import uvicorn

    if args.web:
        from beta_engine.main import app
        from beta_engine.api.gen2_web import mount_web

        mount_web(app, args.run, args.branch, args.port)
        uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1, proxy_headers=False, access_log=False)
    else:
        uvicorn.run("beta_engine.main:app", host="127.0.0.1", port=args.port, workers=1)


if __name__ == "__main__":
    main()
