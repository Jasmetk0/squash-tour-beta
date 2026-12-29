"""Build a synthetic, pre-Schedule Full archive for local ATP template checks."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.experiment_gen2.portable import standalone
from tests.api.test_gen2_ordinary_template_package import _create
from tests.api.test_gen2_template_opening_finals import _request
from tests.support.atp_template_seasons import selection

RECIPES = ("prestart", "live", "two-seasons")


def template_case(case):
    if case == "two-seasons":
        return selection()
    if case in ("prestart", "live"):
        return _request(case == "prestart"), 96
    raise ValueError("Unknown synthetic ATP template")


def export(career):
    # No catalogue key or archive label can grant a template a sporting identity.
    preview = standalone.preview_full_export(career.database)
    _, data = standalone.export_full_archive(
        career.database, expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert data
    return data


def initial(case, directory):
    request, players = template_case(case)
    return _create(directory, request, players=players)


def write(case, path):
    if path.exists() or path.is_symlink() or path.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Choose a new private archive outside the checkout")
    with TemporaryDirectory() as work:
        career = initial(case, Path(work))
        data = export(career)
        with open(
            path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600),
        ) as file:
            file.write(data)
        return {"source": career.opening["edition_package"]["source_fingerprint"],
                "bytes": len(data), "sha256": sha256(data).hexdigest()}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the template export")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=RECIPES)
    parser.add_argument("archive", type=Path, help="New .sqg2 file outside the checkout")
    args = parser.parse_args()
    print(write(args.case, args.archive))
