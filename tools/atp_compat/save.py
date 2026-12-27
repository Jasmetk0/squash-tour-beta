# Disposable probe adapted from ed17376a606b23eba6aef13fe405d1e94dd1309a, .github/workflows/atp-phase4-focused.yml.
import json, os
from pathlib import Path
root = Path(os.environ["RUNNER_TEMP"])/"mixed-entry"
state = root/"expected.json"
root.mkdir()
from tests.api.test_gen2_initial_qualification_byes import (
    _cluster, _enable, _source, _selection, _request, SHAPE, CLOCK, _generation, _prepare, _plan,
    _create, _next, finish_due, _editions, _check_input, CONCRETE_AVAILABILITY,
)
base = _cluster({}).editions[0]
item = _selection(_source(CLOCK, SHAPE), SHAPE, format_template=base.components.format_template)
players = 256
world = _prepare("Synthetic native W52", CLOCK, _generation(players), None)[0].world
mature = sorted(p.player_id for p in world.players if p.age_weeks_at_season_start >= 25*52)
assert len(mature)>=59
declines = _plan(tuple(sorted({p.player_id for p in world.players}-set(mature[:59]))))
item = _enable(item)
item = item.model_copy(update={"profile":item.profile.model_copy(update={"main_close_declines":declines})})
request = _request(item).model_copy(update={"availability_policy":CONCRETE_AVAILABILITY})
career=_create(root,request,players=players,entry_result="entry_portfolio_result.v2")
eid = item.source.edition_id
with career.serve() as tour:
    for w in range(1,8):
        rows=finish_due(tour,w)
        if w==6:
            field=rows[-1]["final_commitment_fields"][eid]
            seats=set(field["selected_main"]+field["selected_qualification"])
            print("Actual commitments",len(seats),flush=True)
            assert len(seats) == 59
        _next(tour,w+1)
    draws=finish_due(tour,8)
    assert draws[0]["outcome"]=="drawn"
    proof=_editions(tour.view())[eid]["canonical_binding"]
    _check_input(proof,seats)
    saved=_next(tour,9)
    state.write_text(json.dumps([career.opening,saved["tour_fingerprint"],request.model_dump_json(),proof]))
    print("Verified short initial Draw",career.run,len(seats)-28,flush=True)
