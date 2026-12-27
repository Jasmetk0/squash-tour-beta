# Disposable probe adapted from ed17376a606b23eba6aef13fe405d1e94dd1309a, .github/workflows/atp-phase4-focused.yml.
import json, os
from pathlib import Path
from hashlib import sha256
from tools.rng_v3.accept_transfer import _transfer
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from unittest.mock import patch
root = Path(os.environ["RUNNER_TEMP"])/"mixed-entry"
state = root/"expected.json"
opening,fp,source,proof=json.loads(state.read_text())
original = root / "career.sqlite"
unchanged = sha256(original.read_bytes()).digest()
with patch.dict(os.environ):
    configure_internal_runtime()
    imported = _transfer(original, opening["run_id"], (opening["branch_id"],))
from tests.api.test_gen2_live_entry_declines import _next, _confirm, _play, _replay_from_root, finish_due
from tests.support.gen2_native import NativeCareer
from tests.api.test_gen2_initial_qualification_byes import _check_awards, _check_partial_publication, _editions
from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
career = NativeCareer(imported, opening)
print("Verified W9 Full Archive and independent cold import", career.run, flush=True)
request=NativeTemplatePackage.model_validate_json(source)
item=request.editions[0]
eid=item.source.edition_id
schedule=item.source.schedule
with career.serve() as tour:
    assert tour.view()["tour_fingerprint"]==fp
    assert _editions(tour.view())[eid]["canonical_binding"]==proof
    finish_due(tour,9)
    q=_play(tour,schedule.qualification)
    between=_next(tour,10)
with career.serve() as tour:
    assert tour.view()["tour_fingerprint"]==between["tour_fingerprint"]
    finish_due(tour,10)
    main=_play(tour,schedule.main)
    _confirm(tour,eid)
    view=_next(tour,11)
ev=view["edition_evidence"][eid]
ids={m["match_id"] for m in ev["matches"]}
assert len(ids)==len(proof["draw_input"]["qualification_player_ids"])+27
_check_awards(proof,q,main,ev["matches"],ev["results"])
_check_partial_publication(view,{eid:proof},ids)
assert len(ids) == len(ev["matches"]) == 58
assert sum(m["rally_count"] for m in ev["matches"]) == 3049
_replay_from_root(career,view)
assert sha256(original.read_bytes()).digest() == unchanged
print("Verified combined short-field v9 W11 and root Replay",len(ids),sum(m["rally_count"] for m in ev["matches"]),flush=True)
