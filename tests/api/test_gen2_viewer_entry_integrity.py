"""A public Entry page must keep checking its archived receipt under an unchanged HEAD."""

from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import saved_reader
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_portable_support import serve_app_inprocess


def test_repeated_public_entry_page_rejects_a_damaged_closed_decision(tmp_path, monkeypatch):
    monkeypatch.setenv(saved_reader.FLAG, "1")
    root = tmp_path / "owned"
    with serve_app_inprocess(root) as (_, client, _):
        career = create(client, "Archived public proof", "synthetic-w52-entry-portfolio-v1", "create-proof")
        initial = call(client, "GET", route(career, "calendar-tour"), 200).json()
        report = invoke(client.base_url, career, initial["saved_head_revision_id"],
                        budget=12, target=3, flags=("--execute-reviewed",))
        assert report["reason"] == "target_reached"
        # W4 starts with W3's second decision already archived and public.
        decision = "native-portfolio:decide:2:2"
        assert decision in [step["command_id"] for step in report["steps"]]

    run, branch = career["run_id"], career["branch_id"]
    revision = report["saved_head"]
    url = f"/viewer/gen2/runs/{run}/entries?revision_id={revision}"
    (path,) = root.rglob("career.sqlite")
    with serve_app_inprocess(root) as (app, client, _):
        assert app.state.active is None and saved_reader.enabled()
        first = call(client, "GET", url, 200).json()
        assert first["revision_id"] == revision
        assert [(row["edition_id"], row["week"], row["slot"]) for row in first["rows"]] == [
            ("synthetic-portfolio-a", 3, 2)]
        assert call(client, "GET", url, 200).json() == first

        with closing(L5Store(path, run_id=run)) as store:
            head = store.branch_head(run, branch)
            assert head[0] == revision
            header = store.read_header(run, *head)
            prefix = store.get_json(header["summary"])["closed"]["tour.receipts"]
            receipts = ClosedSeq("tour.receipts", **prefix).element_digests(store)
            (digest,) = [d for d in receipts if store.get_json(d)["command_id"] == decision]
            with store.db:
                assert store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?",
                                        (b"damaged", digest)).rowcount == 1
            with pytest.raises(G2IntegrityError):
                store.get_blob(digest)
            assert store.branch_head(run, branch) == head
            store.assert_same_file()

        repeat = client.get(url)
        assert app.state.active is None
        # The exact Edition still requires the same W3 slot on the same connection to this server.
        detail = client.get(url + "&edition_id=synthetic-portfolio-a")

    # A new server process has no earlier proof. It must refuse this same list as well.
    with serve_managed(root) as (fresh, _, _):
        cold = fresh.get(url)
    assert (repeat.status_code, detail.status_code, cold.status_code) == (409, 409, 409)
