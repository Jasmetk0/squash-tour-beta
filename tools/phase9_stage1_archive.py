"""Verify the exact private artifact archive before extracting only the Stage 1 inputs.

No network, repository access, or product database operations occur here.
The caller must separately authenticate artifact provenance and private visibility.
"""
from hashlib import file_digest
from pathlib import Path
import re
import shutil
import stat
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def regular_file(info):
    mode = stat.S_IFMT(info.external_attr >> 16)
    return not info.is_dir() and mode in (0, stat.S_IFREG)


def extract_verified(archive, output, *, artifact_digest, database_digest):
    """Fail closed on changed ZIP bytes, ambiguous inputs or changed DB bytes.

    Never extract unrelated artifact members and never overwrite a destination.
    The original ZIP is read only. The temporary extraction is not published
    until both exact hashes have been checked.
    """
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", artifact_digest):
        raise ValueError("Invalid expected artifact digest")
    if not re.fullmatch(r"[0-9a-f]{64}", database_digest):
        raise ValueError("Invalid expected database digest")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with archive.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != artifact_digest.removeprefix("sha256:"):
            raise ValueError("Artifact archive digest mismatch")
        stream.seek(0)
        with ZipFile(stream) as source:
            entries = source.infolist()
            candidates = [
                entry for entry in entries
                if re.fullmatch(r"test_native_[A-Za-z0-9_.-]*0/pair\.db", entry.filename)
            ]
            if len(candidates) != 1 or not regular_file(candidates[0]):
                raise ValueError("Expected exactly one regular native pair.db")
            pair = candidates[0]
            parent = pair.filename.split("/")[0]
            configs = [
                entry for entry in entries
                if entry.filename == f"{parent}/fax-test-points-v1.json"
            ]
            if len(configs) != 1 or not regular_file(configs[0]):
                raise ValueError("Expected exactly one regular point table")
            with TemporaryDirectory(dir=output.parent, prefix="phase9-archive-") as temp:
                stage = Path(temp) / parent
                stage.mkdir(mode=0o700)
                for info, filename in (
                    (pair, "pair.db"), (configs[0], "fax-test-points-v1.json"),
                ):
                    # The two destinations are fixed names, never ZIP paths.
                    with source.open(info) as origin, (stage / filename).open("xb") as target:
                        shutil.copyfileobj(origin, target)
                if sha256(stage / "pair.db") != database_digest:
                    raise ValueError("Extracted database digest mismatch")
                output.mkdir(mode=0o700)
                stage.rename(output / parent)
    return output / parent / "pair.db"


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("usage: phase9_stage1_archive ZIP OUTPUT ARTIFACT_DIGEST DATABASE_SHA256")
    extract_verified(
        Path(sys.argv[1]), Path(sys.argv[2]),
        artifact_digest=sys.argv[3], database_digest=sys.argv[4],
    )
    print("PHASE9_EXACT_ARCHIVE_AND_DATABASE_VERIFIED", flush=True)
