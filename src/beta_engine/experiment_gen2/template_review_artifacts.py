"""Optional in-memory material for independent sport_template_review.mjs verification.

Only the independently scoped synthetic proposal path uses this module. Nothing
is installed, written to disk or declared approved. Default metadata calls do
not retain the bytes.
"""
from hashlib import sha256

from beta_engine.domain.canonical_records import canonical_bytes


_COMPONENTS = frozenset(("format", "award", "entry", "calendar", "compiler", "ranking", "seeding"))


def references(metadata):
    """Enumerate all references, including repeated use across roles."""
    for template in metadata["templates"]:
        if template["components"].keys() != _COMPONENTS:
            raise ValueError("TEMPLATE_REVIEW_COMPONENT_SET")
        yield template["template_sha256"]
        yield from template["components"].values()
    for binding in metadata["bindings"]:
        if binding["state"] != "review_candidate":
            raise ValueError("TEMPLATE_REVIEW_CANDIDATE_REQUIRED")
        yield binding["evidence_sha256"]
        yield binding["binding_sha256"]
        for exception in binding["exceptions"]:
            yield exception["change_sha256"]
            yield exception["evidence_sha256"]


def verify_artifact_bytes(metadata, artifacts):
    """Require the exact content set. Byte equality alone cannot certify the proposal."""
    expected = set(references(metadata))
    if not expected or artifacts.keys() != expected:
        raise ValueError("TEMPLATE_REVIEW_ARTIFACT_SET")
    for digest, blob in artifacts.items():
        if type(blob) is not bytes or not blob or sha256(blob).hexdigest() != digest:
            raise ValueError("TEMPLATE_REVIEW_ARTIFACT_BYTES")


class ReviewDigests:
    def __init__(self, compiler, *, collect=False):
        if type(compiler) is not bytes or not compiler:
            raise ValueError("TEMPLATE_REVIEW_COMPILER_REQUIRED")
        self.artifacts = {} if collect else None
        self.compiler = self.raw(compiler)

    def raw(self, data):
        digest = sha256(data).hexdigest()
        if self.artifacts is not None and self.artifacts.setdefault(digest, data) != data:
            raise ValueError("TEMPLATE_REVIEW_ARTIFACT_CONFLICT")
        return digest

    def record(self, value):
        return self.raw(canonical_bytes(value))


def native_template_review_bundle(request, document, *, scope, reviews, compiler):
    """Return exact review input and private bytes for the entire supplied roster.

    Mixed schedules always include their ordinary feeders. Do not construct
    the roster from the package or use a Finals-only subset as full coverage.
    """
    from beta_engine.experiment_gen2.native_template_finals_review import _review
    from beta_engine.experiment_gen2.ordinary_template_review import _ordinary_review

    digests = ReviewDigests(compiler, collect=True)
    if request.finals:
        metadata = _review(request, document, scope, reviews, digests, include_ordinary=True)
    else:
        metadata = _ordinary_review(request, document, scope, reviews, digests)
    verify_artifact_bytes(metadata, digests.artifacts)
    return metadata, digests.artifacts
