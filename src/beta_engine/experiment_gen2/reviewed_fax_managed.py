"""One operator-pinned four-edition FAX test career in a private Managed catalogue."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.domain.run_containers import (
    INITIAL_BRANCH_DISPLAY_NAME,
    normalize_run_display_name,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.l5store import FAX_SETUP_CREATION, L5Store
from beta_engine.experiment_gen2.managed_registry import ManagedIdentity

PROFILE = "reviewed-fax-w3.v1"
_SIDECARS = ("-wal", "-shm", "-journal")


def _sealed(path: Path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Reviewed FAX source must be a regular closed file")
    for suffix in _SIDECARS:
        sidecar = path.with_name(path.name + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            raise ValueError("Reviewed FAX source has an active SQLite sidecar")
    return info


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size


@dataclass(frozen=True)
class ManagedReviewedFax:
    """Do not accept one of these from an HTTP request.

    The review remains required at every launch. The optional source and digest
    are supplied only for initial registration or exact recovery of its reservation.
    """

    review: FaxW3AdminReview
    display_name: str
    source: Path | None = None
    source_sha256: str | None = None
    draft_review: str | None = None

    def __post_init__(self):
        if not isinstance(self.review, FaxW3AdminReview):
            raise TypeError(
                "Managed FAX requires an independently reviewed W3 publication"
            )
        if normalize_run_display_name(self.display_name) != self.display_name:
            raise ValueError("The Managed FAX name must equal its exact named opening")
        if (self.source is None) != (self.source_sha256 is None):
            raise ValueError(
                "Registration requires both a closed FAX source and its SHA-256"
            )
        if self.source_sha256 is not None and not re.fullmatch(
            r"[a-f0-9]{64}", self.source_sha256
        ):
            raise ValueError("Review the exact FAX primary file SHA-256")
        if self.draft_review is not None and (
            self.source is not None or not isinstance(self.draft_review, str)
            or not re.fullmatch(r"[a-f0-9]{64}", self.draft_review)
        ):
            raise ValueError("Reviewed Working Draft requires its exact fingerprint on an existing career")
        if any(
            not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value)
            for value in (
                self.review.run_id,
                self.review.branch_id,
                self.review.publication_revision,
            )
        ):
            raise ValueError(
                "Reviewed FAX uses an identifier unavailable in the Managed routes"
            )

    @property
    def fingerprint(self):
        return canonical_hash(
            [PROFILE, self.display_name, self.review.model_dump(mode="json")]
        )

    @property
    def command_id(self):
        return "reviewed-fax-" + self.fingerprint[:32]

    @contextmanager
    def _open(self, path, *, sealed):
        info = _sealed(path) if sealed else path.stat()
        with closing(
            L5Store.inspection_reader(
                path,
                self.review.run_id,
                (info.st_dev, info.st_ino),
                immutable=sealed,
            )
        ) as store:
            store.db.execute("PRAGMA query_only=ON")
            yield store

    def inspect(self, path, name, key, *, staging=None):
        if (name, key) != (self.display_name, PROFILE):
            raise ValueError("Managed FAX does not own this name/profile")
        if staging is None:
            staging = path.name == "opening.sqlite" and path.parent.name.startswith(
                ".creating-"
            )
        with self._open(path, sealed=staging) as store:
            # Owned live Drafts are validated by the active child before a
            # command; do not make a journaled Execute impossible to Save.
            head = (
                self.review.verify(store)
                if staging
                else self.review.verify_lineage(store)
            )
            lineage = store.authenticated_lineage(
                self.review.run_id, self.review.branch_id, expected_head=head
            )
            _, _, first = lineage[-1]
            if first["kind"] != FAX_SETUP_CREATION:
                raise ValueError("Reviewed FAX career is missing its native setup")
            origin = store.get_json(first["top"]["fax_setup_origin"])
            if (origin["display_name"], origin["run_id"], origin["branch_id"]) != (
                self.display_name,
                self.review.run_id,
                self.review.branch_id,
            ):
                raise ValueError("Reviewed FAX belongs to a different catalogue record")
        return ManagedIdentity(
            self.review.run_id, self.review.branch_id, self.fingerprint
        )

    def directory(self, opened):
        with self._open(opened.path, sealed=False) as store:
            if store.file_identity != opened.file_identity:
                raise ValueError("Reviewed FAX storage changed while reading branches")
            head, _ = self.review.verify_lineage(store)
        return {
            "run_id": self.review.run_id,
            "primary_branch_id": self.review.branch_id,
            "branches": [
                {
                    "branch_id": self.review.branch_id,
                    "display_name": INITIAL_BRANCH_DISPLAY_NAME,
                    "parent_branch_id": None,
                    "from_revision_id": None,
                    "saved_head_revision_id": head,
                }
            ],
        }

    def initialize(self, staging, name, key):
        if self.source is None or self.source_sha256 is None:
            raise ValueError("This launch cannot create another FAX career")
        if (name, key) != (self.display_name, PROFILE):
            raise ValueError("Wrong reviewed FAX catalogue record")
        source = self.source.absolute()
        before = _sealed(source)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        digest = hashlib.sha256()

        def private_create(path, create_flags):
            return os.open(path, create_flags, 0o600)

        with (
            os.fdopen(os.open(source, flags), "rb") as src,
            open(staging, "xb", opener=private_create) as target,
        ):
            if _identity(os.fstat(src.fileno())) != _identity(before):
                raise ValueError("Reviewed FAX source was replaced before copy")
            while chunk := src.read(1024 * 1024):
                digest.update(chunk)
                target.write(chunk)
        if (
            _identity(_sealed(source)) != _identity(before)
            or digest.hexdigest() != self.source_sha256
        ):
            raise ValueError("Closed FAX source differs from the reviewed SHA-256")

        expected = self.review.publication_revision, self.review.publication_root
        # Audit a distinct copy because the sqlite verifier may create
        # temporary read-sidecar files. Publication itself stays sterile.
        with TemporaryDirectory(
            prefix="verify-reviewed-fax-", dir=staging.parent
        ) as temp:
            witness = Path(temp) / "witness.sqlite"
            with staging.open("rb") as src, witness.open("xb") as target:
                while chunk := src.read(1024 * 1024):
                    target.write(chunk)
            with self._open(witness, sealed=False) as store:
                if self.review.verify(store) != expected:
                    raise ValueError(
                        "Register only the original W3 publication, not a played descendant"
                    )
                with closing(
                    self.review.open(store, expected_head=expected)
                ) as runtime:
                    if (runtime.head_id, runtime.head_root) != expected:
                        raise ValueError(
                            "Reviewed FAX replay did not reach the exact publication"
                        )
        return self.inspect(staging, name, key, staging=True)
