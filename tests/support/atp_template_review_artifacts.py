"""Write a new private synthetic bundle for the independent review planner."""
import argparse
import json
import os
from pathlib import Path

from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from beta_engine.experiment_gen2.ordinary_template_review import EditionReview, ReviewEdition, ReviewScope
from beta_engine.experiment_gen2.template_review_artifacts import (
    native_template_review_bundle, references, verify_artifact_bytes,
)
from scripts.check_atp_earth_w52_acceptance import _outside_checkout, _write_private
from tests.api.test_gen2_ordinary_template_review import COMPILER, _fixture
from tests.api.test_gen2_template_finals_policy import _portfolio


def _seasons():
    """Authored proposals for the ten-event synthetic W1 + Finals exercise."""
    from tests.api.test_gen2_ordinary_template_ranking_periods import PROPOSAL
    from tests.api.test_gen2_ordinary_template_two_seasons import HORIZON
    from tests.api.test_gen2_publication_timeline import change
    from tests.support.atp_template_seasons import selection

    # This roster, version and publication policy do not come from compiler output.
    roster = (
        (2030, "synthetic-centre", "opening"),
        (2030, "synthetic-open-0-1", "main16"),
        (2030, "synthetic-open-0-2", "main16"),
        (2030, "synthetic-open-0-3", "main16"),
        (2031, "synthetic-open-1-0", "main16"),
        (2031, "synthetic-open-1-1", "main16"),
        (2031, "synthetic-open-1-2", "main32"),
        (2031, "synthetic-open-1-3", "main32"),
        (2030, "synthetic-finals-0", "finals-best4"),
        (2031, "synthetic-finals-1", "finals-best2"),
    )
    scope = ReviewScope(
        id="synthetic-w52-two-seasons", first_year=2030, last_year=2031,
        expected_editions=tuple(ReviewEdition(id=eid, year=year) for year, eid, _ in roster),
    )
    later = change(HORIZON, 5, 5).ranking
    reviews = tuple(EditionReview(
        edition_id=eid, template_id=f"synthetic-{kind}", template_version="v1",
        ranking=PROPOSAL if kind == "opening" else later,
        evidence=f"Synthetic exercise {year} {eid} {kind}".encode(), exceptions=(),
    ) for year, eid, kind in roster)
    request, _ = selection()
    return request, scope, reviews


CASES = {"mixed": _portfolio, "ordinary": lambda: _fixture(27), "two-seasons": _seasons}


def prepare(fixture):
    request, scope, reviews = CASES[fixture]()
    return native_template_review_bundle(
        request, compile_native_template_package(request), scope=scope, reviews=reviews, compiler=COMPILER,
    )


def write_private(directory, metadata, artifacts):
    _outside_checkout(directory)
    verify_artifact_bytes(metadata, artifacts)
    directory.mkdir(mode=0o700, exist_ok=False)
    store = directory / "artifacts"
    store.mkdir(mode=0o700)
    for digest, blob in artifacts.items():
        with open(store / digest, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            stream.write(blob)
    # A missing reference file makes a partial write unambiguous.
    _write_private(directory / "reference.json", metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", choices=CASES)
    parser.add_argument("--private-bundle", type=Path, required=True)
    args = parser.parse_args()
    metadata, artifacts = prepare(args.fixture)
    write_private(args.private_bundle, metadata, artifacts)
    print(json.dumps({
        "synthetic": True, "historical_edition_credit": 0, "approval_authority": False,
        "template_count": len(metadata["templates"]), "edition_count": len(metadata["bindings"]),
        "reference_count": len(list(references(metadata))), "artifact_count": len(artifacts),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
