"""Detect edits across a FIFA review without sharing a persistent input cache."""

from hashlib import sha256
from pathlib import Path

from scripts.audit_fifa_dimension_scores_against_prototype import DEFAULT_PROTOTYPE
from scripts.build_fifa_observation_identity_resolutions import RESEARCH
from scripts.reconcile_fifa_big_count_identities import (
    DEFAULT_EARTH_ROOT, DEFAULT_OVERRIDES as BIG_MAPPING, DEFAULT_SOURCE as BIG_SOURCE,
)
from scripts.reconcile_fifa_professional_2023_identities import (
    DEFAULT_OVERRIDES as PRO_MAPPING, DEFAULT_SOURCE as PRO_SOURCE,
)


def _paths():
    yield from (RESEARCH, DEFAULT_PROTOTYPE, BIG_MAPPING, PRO_MAPPING, BIG_SOURCE, PRO_SOURCE)
    root = RESEARCH.parent
    for name in ("sources", "observation_manifests", "countries"):
        yield from (root / name / "fifa_earth").glob("*.json")
    yield from (root / "calibration").glob("fifa_*.json")
    yield from (root / "observations").rglob("fifa*.json")
    yield DEFAULT_EARTH_ROOT / "index.json"
    yield from DEFAULT_EARTH_ROOT.glob("*/country.json")
    yield from DEFAULT_EARTH_ROOT.glob("*/attributes/population.json")


def _version(path: Path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _fingerprint(path: Path):
    before = _version(path)
    digest = sha256(path.read_bytes()).digest()
    if before != _version(path):
        raise ValueError(f"FIFA input changed while reading {path}")
    return before, digest


def input_fingerprints():
    """Cover authoring files as well as policy, model and factual JSON inputs.

    This extra edit check is independent of the authoritative source validators
    and semantic fingerprints in the two canonical index builds.
    """
    return {path: _fingerprint(path) for path in set(_paths())}
