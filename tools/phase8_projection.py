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


def trial(tag):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    spec=json.loads(Path("../engine/fax-proof/inputs.json").read_bytes())
    db=PRIVATE/("summary-proof-"+tag+".sqlite")
    source=PRIVATE/"restored-before-finals.db"
    run,branch=spec["run"],spec["branch"]
    assert source.is_file() and not db.exists()
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(db)) as dest:
        src.backup(dest)
    row={"tag":tag,"sha":os.environ["GITHUB_SHA"],"copy":digest(db),"initial":size(db)}
    metrics=row["timings"]={}
    with closing(L5Store(db,run_id=run)) as store, closing(L5Runtime.open(store,run,branch,semantic=True)) as rt:
        assert not rt.pending and rt.state.week.ordinal==60
        def read_results():
            return rt.ranking_results(rt.state,rt.cp,rt.state.week,rt.clock)
        for key,query in [("tour.results",read_results),("tour.submissions",rt.closed_submissions)]:
            keys=rt.closed[key].element_digests(rt.sink)
            print("P8_SEQUENCE", tag, key, len(keys), flush=True)
            if not keys:
                # The signed FAX draws can carry entry evidence outside the
                # generic submission stream. Verify absence against all owners.
                from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
                assert key == "tour.submissions" and rt.closed[key].base == 0
                authorities = rt.closed["tour.editions"].element_digests(rt.sink)
                assert len(authorities) == 79
                for item in authorities:
                    owner = CalendarEditionAuthority.model_validate_json(rt.sink.get_blob(item))
                    assert owner.result_confirmed and not owner.submissions
                assert query() == () and query() == ()
                row[key] = dict(keys=0, entries=0, evidence=canonical_hash([]),
                                owners=len(authorities), rejected=None)
                print("P8_ABSENT", tag, key, len(authorities), "no negative claim", flush=True)
                continue
            with meter(key+"/initial",store,metrics):
                first=query()
            with meter(key+"/repeat",store,metrics):
                assert first==query()
            assert first
            row[key]={"keys":len(keys),"entries":len(first),"evidence":canonical_hash([r.model_dump(mode="json") for r in first])}
            for i in range(3):
                store.db.execute("BEGIN")
                store.put_blob("uncommitted-"+key+str(i))
                store.db.rollback()
                with meter(key+"/recheck"+str(i),store,metrics):
                    again=query()
                assert again==first
            print("P8_READ", tag, key, len(first), row[key]["evidence"], flush=True)
            victim=keys[-1]
            with closing(L5Store(db,run_id=run)) as other:
                saved=other.db.execute("SELECT body FROM l5_blobs WHERE digest=?",(victim,)).fetchone()[0]
                assert other.db.execute("DELETE FROM l5_blobs WHERE digest=?",(victim,)).rowcount==1
                try:
                    query()
                except G2IntegrityError:
                    row[key]["rejected"]=True
                else:
                    row[key]["rejected"]=False
                other.db.execute("INSERT INTO l5_blobs VALUES (?,?)",(victim,saved))
            assert first==query()
            print("P8_DAMAGE", tag, key, row[key]["rejected"], flush=True)
            if tag[0]!="A":
                assert row[key]["rejected"]
        assert store.db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
    print("CLOSED8",json.dumps(row),flush=True)
    (PRIVATE/("summary-"+tag+".json")).write_text(json.dumps(row))
    db.unlink()


if __name__=="__main__":
    assert __debug__
    trial(sys.argv[1])
