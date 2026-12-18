"""Registry/HTTP refusal controls, not a sporting W3 fixture."""

import asyncio
from dataclasses import replace
from hashlib import file_digest

import pytest

from beta_engine.api.gen2_managed_admin import create_managed_admin_app
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.fax_neutral_setup import create_neutral_setup
from beta_engine.experiment_gen2.managed_registry import ManagedRegistryError
from beta_engine.experiment_gen2.reviewed_fax_managed import PROFILE, ManagedReviewedFax
from tests.api.gen2_managed_reviewed_fax_acceptance import serve
from tests.support.gen2_managed import call

pytestmark = pytest.mark.pr_critical

_NAME = "Generated FAX admission only"


def _record(path):
    created = create_neutral_setup(path, display_name=_NAME)
    with path.open("rb") as stream:
        sha = file_digest(stream, "sha256").hexdigest()
    return ManagedReviewedFax(
        FaxW3AdminReview(
            run_id=created["run_id"],
            branch_id=created["branch_id"],
            publication_revision=created["head"],
            publication_root=created["root"],
            world_document="1" * 64,
            calendar_document="2" * 64,
        ),
        _NAME,
        path,
        sha,
    )


@pytest.mark.parametrize("reason", ["inert", "bad-digest", "sidecar"])
def test_failed_explicit_registration_does_not_publish_or_mutate_source(
    tmp_path, reason
):
    source, root = tmp_path / "neutral.sqlite", tmp_path / "catalogue"
    record = _record(source)
    raw = source.read_bytes()
    if reason == "bad-digest":
        record = replace(record, source_sha256="b" * 64)
    elif reason == "sidecar":
        source.with_name(source.name + "-wal").write_bytes(b"not a sealed primary")
    app = create_managed_admin_app(root, port=8765, reviewed_fax=record)

    async def open_app():
        async with app.router.lifespan_context(app):
            pytest.fail("An inert or unbound FAX source cannot start")

    with pytest.raises(ManagedRegistryError, match="creation did not complete"):
        asyncio.run(open_app())
    assert source.read_bytes() == raw
    assert list((root / "runs").glob("*/career.sqlite")) == []
    review = tmp_path / "review.json"
    review.write_text(record.review.model_dump_json(), encoding="utf-8")
    with serve(root, review, _NAME) as client:
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": []}
        assert call(client, "GET", "/admin/gen2/runs/pending", 200).json() == {
            "pending": []
        }
        call(
            client,
            "POST",
            f"/admin/gen2/runs/reservations/{record.command_id}/cancel",
            404,
            data={},
        )


def test_fax_is_not_a_public_creation_profile_even_with_review_config(tmp_path):
    record = _record(tmp_path / "neutral.sqlite")
    review = tmp_path / "review.json"
    review.write_text(record.review.model_dump_json(), encoding="utf-8")
    root = tmp_path / "catalogue"
    with serve(root, review, _NAME) as client:
        call(client, "GET", f"/admin/gen2/profiles/{PROFILE}", 404)
        call(
            client,
            "POST",
            "/admin/gen2/runs/preview",
            422,
            data={"display_name": _NAME, "profile_id": PROFILE},
        )
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": []}
        assert list((root / "runs").iterdir()) == []
