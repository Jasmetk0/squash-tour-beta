"""Read the independent pytest collection log without treating collection as execution."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from tools.release_calendar_checks import require


def is_node_line(line: str) -> bool:
    # Linear parsing also bounds work for a malformed very long collection line.
    path, separator, name = line.partition(".py::")
    return bool(path and separator and name) and not any(char.isspace() for char in line)


def validate_collection(path: Path, selectors: tuple[str, ...] | list[str]) -> dict:
    with path.open("rb") as stream:
        raw = stream.read(8_000_001)
    require(len(raw) <= 8_000_000, "Collection log exceeds bounded parser size")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("Collection log must be UTF-8") from error
    require("\x00" not in text, "Collection log must be UTF-8")
    actual = [line.strip() for line in text.splitlines() if is_node_line(line.strip())]
    require(bool(selectors) and len(set(selectors)) == len(selectors),
            "Missing or duplicate planned collection nodes")
    require(Counter(actual) == Counter(selectors), "Collection exact nodes differ")
    return {"collected_nodes": list(selectors), "count": len(actual)}
