"""Keep operator-selected JSON report destinations separate from their inputs."""

from __future__ import annotations

import os
import stat
from pathlib import Path


def _input_identities(destination: Path, inputs):
    target = destination.resolve()
    for source in inputs:
        if source is None:
            continue
        # The optional points registry may not exist. Do not create it as output.
        if source.resolve() == target:
            raise ValueError("Report output must differ from its inputs")
        try:
            yield source.stat()
        except FileNotFoundError:
            continue


def write_report(destination: Path, content: str, *inputs: Path | None) -> None:
    """Replace a report only after checking the actual file opened for writing."""
    identities = tuple(_input_identities(destination, inputs))
    # Append opens even an existing output without truncating it. A hard link or
    # a changed destination alias must be detected on this same descriptor.
    with destination.open("a", encoding="utf-8") as stream:
        opened = os.fstat(stream.fileno())
        if any(os.path.samestat(opened, source) for source in identities):
            raise ValueError("Report output must differ from its inputs")
        if stat.S_ISREG(opened.st_mode):
            stream.seek(0)
            stream.truncate()
        stream.write(content)
