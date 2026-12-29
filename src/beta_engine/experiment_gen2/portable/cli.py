"""CLI subcommand handlers for portable archive export, validate, and import."""

from __future__ import annotations

import argparse
import json
from typing import Any

from beta_engine.experiment_gen2.portable.standalone import (
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    import_standalone_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
    validate_archive_file,
)


def _export_operations(args: argparse.Namespace, parser: argparse.ArgumentParser):
    branches = args.branches or []
    if args.mode == "full_run":
        return preview_full_export, export_full_archive, {}
    if args.mode == "custom_branches":
        return preview_custom_export, export_custom_archive, {"selected_branch_ids": branches}
    if len(branches) > 1:
        parser.error("compact_snapshot accepts at most one --branch")
    return preview_compact_snapshot, export_compact_snapshot, {"branch_id": branches[0] if branches else None}


def _run_export_cli(args: argparse.Namespace, parser: argparse.ArgumentParser) -> dict[str, Any]:
    preview_export, write_export, selection = _export_operations(args, parser)
    options = dict(display_name=args.display_name, profile_key=args.profile_key, **selection)
    preview = preview_export(args.database, **options)
    if args.confirm_digest is None:
        return {**preview, "preview_only": True}
    if args.output is None:
        parser.error("export-archive --confirm-digest requires an OUTPUT path")
    receipt, _ = write_export(
        args.database, args.output,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=args.confirm_digest,
        **options,
    )
    return {**receipt, "preview_only": False}


def dispatch_archive_cli(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """Execute export-archive, validate-archive, or import-archive CLI commands."""
    if args.action == "export-archive":
        print(json.dumps(_run_export_cli(args, parser), indent=2))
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
        mode=getattr(args, "import_mode", "new"),
    )
    print(json.dumps({**receipt, "preview_only": False}, indent=2))
