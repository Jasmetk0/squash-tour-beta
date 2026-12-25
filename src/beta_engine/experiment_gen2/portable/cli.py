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


def _run_export_cli(args: argparse.Namespace, parser: argparse.ArgumentParser) -> dict[str, Any]:
    mode = args.mode
    branches = args.branches or []
    if mode == "compact_snapshot" and len(branches) > 1:
        parser.error("compact_snapshot accepts at most one --branch")

    common = {"display_name": args.display_name, "profile_key": args.profile_key}
    if mode == "full_run":
        preview = preview_full_export(args.database, **common)
    elif mode == "custom_branches":
        preview = preview_custom_export(args.database, selected_branch_ids=branches, **common)
    else:
        preview = preview_compact_snapshot(args.database, branch_id=branches[0] if branches else None, **common)

    if args.confirm_digest is None:
        return {**preview, "preview_only": True}
    if args.output is None:
        parser.error("export-archive --confirm-digest requires an OUTPUT path")

    export_kwargs = {
        **common,
        "expected_branch_heads": preview["expected_branch_heads"],
        "expected_archive_digest": args.confirm_digest,
    }
    if mode == "full_run":
        receipt, _ = export_full_archive(args.database, args.output, **export_kwargs)
    elif mode == "custom_branches":
        receipt, _ = export_custom_archive(args.database, args.output, selected_branch_ids=branches, **export_kwargs)
    else:
        receipt, _ = export_compact_snapshot(
            args.database, args.output, branch_id=branches[0] if branches else None, **export_kwargs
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
