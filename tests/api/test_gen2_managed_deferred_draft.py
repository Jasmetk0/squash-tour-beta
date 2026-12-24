"""A private postponed Edition cannot claim a reviewed auto-entry identity."""

import pytest

from tests.support.gen2_managed import call, create, route, serve_managed


@pytest.mark.smoke
def test_managed_draft_cannot_claim_approved_automatic_edition(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, _, _):
        run = create(client, "Deferred planning beside auto Entry", "synthetic-w52-auto-entry-v1", "deferred-auto")
        tour = route(run, "calendar-tour")
        saved = call(client, "GET", tour, 200).json()
        lane = tour + "/edition-drafts"
        book = call(client, "GET", lane, 200)
        command = {
            "command_id": "claim-auto-identity",
            "position": book.json()["position"],
            "draft": {"edition_id": "synthetic-automatic-entry", "name": "Private idea"},
        }
        denied = call(client, "POST", lane + "/preview", 409, data=command,
                      snapshot=book.headers["X-Gen2-Managed-Snapshot"])
        assert "already owns this identity" in denied.text
        assert call(client, "GET", lane, 200).json() == book.json()
        assert call(client, "GET", tour, 200).json() == saved
