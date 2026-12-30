"""Check the Saved dependency of the first native sporting command before Compact v1."""

from typing import Any

from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.portable.models import (
    HEX64_RE,
    PortableArchiveError,
    fail,
)


def require_compact_sporting_root(
    store: L5Store, head: dict[str, Any], summary: dict[str, Any],
) -> None:
    """Mirror the live receipt boundary of l5_unchanged_root on the selected sporting timeline."""
    def read(digest: str) -> dict[str, Any]:
        if not isinstance(digest, str) or not HEX64_RE.fullmatch(digest):
            raise ValueError("Invalid Tour blob reference")
        return store.get_json(digest)

    try:
        facts = summary["facts"]
        origin = facts["native_creation"]["revision_id"]
        tour = read(head["components"]["calendar_tour_authority"])
        if not isinstance(origin, str) or not origin or tour["frame"]["competition_root_saved_head"] != origin:
            raise ValueError("Tour Saved root differs from native creation")
        prefix = read(tour["root_tour"])["receipts"]
        seq = tour["seqs"]["tour.receipts"]
        base, window, count = seq["base"], seq["window"], seq["count"]
        closed = summary["closed"]["tour.receipts"]
        if (
            not isinstance(prefix, list) or not isinstance(window, list)
            or type(base) is not int or base < 0 or type(closed["base"]) is not int or base != closed["base"]
            or type(count) is not int or count != base + len(window) or count < len(prefix)
            or seq["closed_root"] != ClosedSeq("tour.receipts", **closed).root
            or facts["root_prefix_verified"] is not True
        ):
            raise ValueError("Invalid Tour receipt window or root prefix")

        index = len(prefix) - base
        if index < 0:
            # Already covered by L5's closed history. The first live receipt is a later command.
            return
        if index < len(window):
            actual = read(window[index])["request"]["command"]["expected_saved_head"]
            if not isinstance(actual, str) or not actual:
                raise ValueError("First sporting command lacks its Saved head")
            if actual == origin:
                return
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise PortableArchiveError("invalid_source_lineage", f"Invalid native sporting ancestry: {exc}") from exc

    # An indirect first command needs authenticated administrative revisions. With
    # no command yet, the next one would name the synthetic Compact base itself.
    fail(
        "compact_snapshot_requires_saved_ancestry",
        "Compact snapshot cannot preserve the Saved ancestry of the first sporting command. "
        "Export a Full or Custom archive of the original career instead.",
    )
