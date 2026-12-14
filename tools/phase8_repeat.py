"""Private, sequential paired trials from a checked FAX prefix; no exported state."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time

from tools import gen2_fax_regular as game
from tools.phase5_fax_inputs import PRIVATE, digest, revisions
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2 import fax_finals_race as finals
from beta_engine.experiment_gen2.fax_finals_entry import COMMAND, SCOPE
from beta_engine.experiment_gen2.l5audit import lineage
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.experiment_gen2.fax_regular_sources import sources
from beta_engine.domain.run_packages import canonical_hash


def io():
    return {k:int(v) for k,v in (line.split(':') for line in Path('/proc/self/io').read_text().splitlines())}


def size(db):
    return [p.stat().st_size if p.exists() else 0 for p in (db, Path(str(db)+'-wal'), Path(str(db)+'-shm'))]


@contextmanager
def meter(name, store, data):
    before=store.counters.as_dict()
    reads=io()
    cpu=time.process_time()
    start=time.monotonic()
    yield
    elapsed=time.monotonic()-start
    used=time.process_time()-cpu
    fields=dict(wall=round(elapsed,6),cpu=round(used,6),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    fields.update({k:v-reads[k] for k,v in io().items() if k != 'cancelled_write_bytes'})
    fields.update({k:v-before[k] for k,v in store.counters.as_dict().items() if v!=before[k]})
    data[name]=fields


def title(rt,store,data):
    with meter("receipts",store,data):
        terms=finals.completions(rt)
    with meter("ranking",store,data):
        pub=rt.ranking_results(rt.state,rt.cp,rt.state.week,rt.clock)
    packages=sources(rt)[0]
    plan=FaxReferenceFinalsPlan.model_validate_json(Path('tests/support/fax_reference_finals_v1.json').read_bytes())
    calendar=CalendarPackageRunAdapter.project_calendar(packages,package_id=CALENDAR)
    events={e.event_id:e for e in calendar.calendar.events}
    with meter("awards",store,data):
        by={(r.edition_id,r.player_id):r for r in pub}
        counts=[len(finals.checked_awards(rt,e,t,by,plan,events[e])[1]) for e,t in sorted(terms.items())]
        assert not by and sum(counts)==len(pub)==300
    with meter("winners",store,data):
        winners=tuple(finals.winner(rt,e,terms[e]) for e in plan.direct_entry_event_ids)
    with meter("winners_repeat",store,data):
        repeated=tuple(finals.winner(rt,e,terms[e]) for e in plan.direct_entry_event_ids)
    assert repeated==winners
    print("ABSENCE8",json.dumps([len(known) for _,known in (getattr(rt,"_absent_matches",()) or (None,()))[1]]),flush=True)
    return dict(receipts=canonical_hash(terms),published=canonical_hash([p.model_dump(mode="json") for p in pub]),
                winners=canonical_hash(winners),counts=counts)


def choose(rt,store,data):
    cmd=game.proposal(rt,"resolve-live-entry",COMMAND,SCOPE)
    with meter("preview",store,data):
        review=rt.preview(cmd)[0]
    request=dict(command=cmd.model_dump(mode="json"),
                 expected_preview_fingerprint=review["preview_fingerprint"],explicit_confirmation=True)
    with meter("execute",store,data):
        result=rt.execute(request)
    assert result==review["impact"] and len(rt.pending)==1
    assert rt.execute(request)==result and len(rt.pending)==1
    with meter("save",store,data):
        saved=rt.save(next(revisions(61)))
    return dict(review=canonical_hash(review),result=canonical_hash(result),head=saved["revision_id"],
                selection=result["entry"]["selection"],race=result["entry"]["race"])


def trial(through, code):
    folder=Path('../engine/fax-proof')
    spec=json.loads((folder/'inputs.json').read_bytes())
    seal=json.loads((folder/'seal.json').read_bytes())
    assert spec['gen2_seed']==231 and spec["population_seed"]==200001 and spec["size"]==1000
    assert seal["through"]==through
    branch=spec['branch']
    run=spec['run']
    db=PRIVATE/("pair-test-"+str(through)+"-"+code+".db")
    source=PRIVATE/("restored-"+(PRIVATE/"current-restore").read_text(encoding="ascii")+".db")
    assert not db.exists()
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(db)) as dest:
        src.backup(dest)
    answer=dict(through=through,code=code,sha=os.environ["GITHUB_SHA"],initial=size(db),copy=digest(db))
    data=answer["data"]={}
    with closing(L5Store(db,run_id=run)) as store:
        with meter("open",store,data):
            rt=L5Runtime.open(store,run,branch,semantic=True)
        with closing(rt):
            assert not rt.pending and game.state_hashes(rt)==seal["state"]
            assert lineage(store,run,branch)==[(row["id"],row["root"]) for row in seal["history"]]
            proof=(title if through==5 else choose)(rt,store,data)
            proof["state"]=game.state_hashes(rt)
            proof["history"]=canonical_hash(lineage(store,run,branch))
            rt._check_head()
            answer["during"]=size(db)
    with closing(L5Store(db,run_id=run)) as store:
        with meter("reopen",store,data):
            rt=L5Runtime.open(store,run,branch,semantic=True)
        with closing(rt):
            assert not rt.pending and game.state_hashes(rt)==proof["state"]
            assert canonical_hash(lineage(store,run,branch))==proof["history"]
        assert store.db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
    answer.update(proof=canonical_hash(proof),state=proof["state"]["root"],final=size(db))
    print("PAIR8",json.dumps(answer),flush=True)
    (PRIVATE/(str(through)+"-"+code+".json")).write_text(json.dumps(answer))
    if code.startswith("B"):
        from beta_engine.experiment_gen2.ledger import G2IntegrityError
        with closing(L5Store(db,run_id=run)) as store:
            with closing(L5Runtime.open(store,run,branch,semantic=True)) as rt:
                assert not rt._absent_matches
                terms=finals.completions(rt)
                plan=FaxReferenceFinalsPlan.model_validate_json(Path('tests/support/fax_reference_finals_v1.json').read_bytes())
                event=plan.direct_entry_event_ids[0]
                winner=finals.winner(rt,event,terms[event])
                assert winner==finals.winner(rt,event,terms[event])
                assert rt._absent_matches and rt._absent_matches[1][0][1]
                victim=sorted(rt._absent_matches[1][0][1])[0]
                with closing(L5Store(db,run_id=run)) as writer:
                    assert writer.db.execute("DELETE FROM l5_blobs WHERE digest=?",(victim,)).rowcount==1
                try:
                    finals.winner(rt,event,terms[event])
                except G2IntegrityError as exc:
                    assert "missing" in str(exc) and not rt._absent_matches
                    print("ABSENCE8_REJECT",code,flush=True)
                else:
                    raise AssertionError("an earlier deleted event escaped real title validation")
    db.unlink()


if __name__=="__main__":
    assert __debug__
    trial(int(sys.argv[1]),sys.argv[2])
