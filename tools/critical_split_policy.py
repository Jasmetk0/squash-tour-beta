"""Exact source-pinned exception to whole-module critical scheduling."""

from hashlib import sha256
from pathlib import Path


# This expensive module has only two individually isolated HTTP/SQLite cases.
# Each creates its own tmp_path database and server; it does not share the
# expensive session seeds. Keep all other modules whole. Source run 50346887488.
# A changed selection or any new fixture dependency falls back to the module.
_CLOSURE_MODULE = "tests/api/test_calendar_native_tournament_result_closure_flow.py"
REVIEWED_SPLIT_CASES = {
    _CLOSURE_MODULE: frozenset(
        f"{_CLOSURE_MODULE}::test_close_native_eight_results_from_signed_saved_player_history[{width}]"
        for width in (52, 80)
    ),
}
_SPLIT_FIXTURES = frozenset({"tmp_path", "tmp_path_factory", "request", "width"})
REVIEWED_SPLIT_SHA256 = {
    _CLOSURE_MODULE: "3df308292bc6dfc4d3e6917565e8d352feb6d5e5c34f9d8fc6da52b519277bb8",
}


def reviewed_split_source_matches(module, *, source_hashes=REVIEWED_SPLIT_SHA256):
    try:
        return sha256(Path(module).read_bytes()).hexdigest() == source_hashes[module]
    except (OSError, KeyError):
        return False



def approved_split_modules(nodes):
    """Permit only the complete reviewed roster at its exact source version."""
    collected = {module: set() for module in REVIEWED_SPLIT_CASES}
    for node in nodes:
        module = node.split("::", 1)[0]
        if module in collected:
            collected[module].add(node)
    return frozenset(
        module for module, members in collected.items()
        if members == REVIEWED_SPLIT_CASES[module] and reviewed_split_source_matches(module)
    )
