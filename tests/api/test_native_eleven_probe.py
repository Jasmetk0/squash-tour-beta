import pytest
from tests.api.test_fax_opening_competition import _prepared_pair
from tests.api.test_fax_native_opening import _tour, _http, _save

@pytest.mark.smoke
def test_eleven(tmp_path):
    with _prepared_pair(tmp_path, history_stage="history-eleven-notice") as context:
        server, scope, history, health, stage, _, _ = context
        url = _tour(server, scope)
        draft = stage("native", health["saved_revision_id"])
        head = _save(url, draft)
        view = _http(url)
        assert view["saved_head_revision_id"] == head
        print("Reopened W1", head, view["transition_blockers"], flush=True)
        assert "opening_entry_required:W1" in view["transition_blockers"]
