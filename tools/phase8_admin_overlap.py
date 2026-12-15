"""Private diagnostic. Fixed W5 prefix and W6 confirmation under one-reader admission."""
import asyncio
import gc
import weakref
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time
from unittest.mock import patch
from uuid import UUID

from tools import gen2_fax_regular as game
from tools.phase5_fax_inputs import PRIVATE, digest, revisions
from tools.phase5_fax_chain import DB
from beta_engine.api import gen2_admin
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2.l5audit import replay_audit, lineage
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from fastapi import HTTPException, Request

proof = Path('../A/fax-proof')
spec = json.loads((proof/'inputs.json').read_bytes())
prior = json.loads((proof/'through-05.json').read_bytes())
oracle = json.loads(Path('docs/diagnostics/gen2_phase6/reference.json').read_bytes())['ledger']
assert prior['through'] == 5 and len(prior['history']) == 23 and prior['commands'] == 48
run, branch = spec['run'], spec['branch']
tag, operation = sys.argv[1:]
mode=tag[2:]
db = PRIVATE / ('case-' + tag + '.sqlite')
report = PRIVATE / ('overlap-' + tag + '.json')
gc_stats={'generation':[0,0,0],'total_s':0.0}
def collect(phase, data):
    if phase=='start':
        gc_stats['start']=time.monotonic()
    elif phase=='stop':
        gc_stats['generation'][data['generation']]+=1
        gc_stats['total_s']+=time.monotonic()-gc_stats.get('start',time.monotonic())
stats = json.loads(report.read_bytes()) if report.exists() else {'label':tag, 'metrics':{}, 'proof':{}}
sql = Counter()
revision = next(revisions(6))
assert oracle[23][0] == revision

def start():
    io = dict(x.split(': ') for x in Path('/proc/self/io').read_text().splitlines())
    return [time.monotonic(), time.process_time(), *[int(io[k]) for k in ('read_bytes','write_bytes','rchar','wchar')],sql.total()]

def finish(label, begin):
    current = start()
    delta = [round(y-x,6) for x,y in zip(begin,current)]
    entry = dict(zip(('wall','cpu','physical_read','physical_write','logical_read','logical_write','sql'),delta))
    entry['rss_kib_process_peak'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    stats['metrics'][label]=entry
    print('OVERLAP',tag,label,json.dumps(entry),flush=True)

def keep(key, value):
    stats['proof'][key] = game.canonical_hash(value)

def trace(stmt):
    sql[stmt.lstrip()[:12].split()[0].upper()]+=1

def request(view):
    return Request({'type':'http','method':'POST','headers':[(b'x-gen2-snapshot',view['snapshot'].encode())]})

async def measure():
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(db)) as dst:
        src.backup(dst)
    stats['bytes_original']=db.stat().st_size
    keep('source',digest(db))
    begin=start()
    app=gen2_admin.create_gen2_admin_app(db,run,branch)
    routes={r.name:r.endpoint for r in app.routes if hasattr(r,'endpoint')}
    async with app.router.lifespan_context(app):
        rt=app.state.gen2
        rt.store.db.set_trace_callback(trace)
        finish('open',begin)
        assert game.state_hashes(rt)==prior['state']
        assert rt.closed['cp.events'].base==42 and rt.closed['tour.editions'].base==7
        assert len(rt.cp.players)==1000 and not rt.pending
        begin=start()
        active=json.loads((await routes['active']()).body)
        assert active['data']['history_mode']=='serial' and active['data']['saved']
        finish('active',begin)
        ready=game.pending_entry(rt)['pending_opening_entry']
        command=game.proposal(rt,'resolve-live-entry',ready['command_id'],game.REGULAR_SCOPE)
        begin=start()
        preview=await routes['preview'](request(active),command)
        finish('preview',begin)
        keep('preview',preview)
        commit=gen2_admin.CalendarTourCommit(command=command,expected_preview_fingerprint=preview['preview_fingerprint'],explicit_confirmation=True)
        started=asyncio.Event()
        marks=[]
        live=[]
        observed=0
        original=history._event

        def observe(runtime,digest):
            nonlocal observed
            observed+=1
            if observed==(4 if mode in ('mid','rejected') else 1):
                marks.append(start())
                started.set()
            event=original(runtime,digest)
            if event is not None and not live:
                try:
                    live.append(weakref.ref(event))
                except TypeError:
                    stats["weakref"]="unsupported"
            return event

        async def verify():
            try:
                view=await routes['verified'](active['snapshot'])
            except HTTPException as exc:
                assert exc.status_code==409 and 'Stale Admin snapshot' in str(exc.detail),exc
                return 'stale-rejected'
            finally:
                started.set()
            report=json.loads(view.body)
            assert report['complete_edition_history']
            stats['verified_before_confirm']=game.canonical_hash(report['data'])
            stats['events_seen']=observed
            return 'complete-before-execute'

        async def reject():
            await started.wait()
            bad=commit.model_copy(update={'expected_preview_fingerprint':'0'*64})
            try:
                await routes['execute'](request(active),bad,False)
            except HTTPException as exc:
                assert exc.status_code==409 and 'stale' in str(exc.detail).lower(),exc
            else:
                raise AssertionError('stale preview accepted')
            assert not rt.pending and game.state_hashes(rt)==prior['state']
            assert app.state.active_read.lock.locked()
            stats['rejected']=True

        async def confirm():
            await started.wait()
            assert marks
            finish('queue',marks[0])
            gc.callbacks.append(collect)
            stats['before']=[gc.get_freeze_count(), bool(live and live[0]() is not None)]
            normal=rt.execute
            def measured(*a,**kw):
                stats['to_reducer']=round(time.monotonic()-first[0],6)
                stats['event_at_entry']=bool(live and live[0]() is not None)
                return normal(*a,**kw)
            first=start()
            try:
                with patch.object(rt, 'execute',measured):
                    result=await routes['execute'](request(active),commit,False)
            finally:
                gc.callbacks.remove(collect)
            finish('execute',first)
            stats['gc']=[gc_stats['generation'],round(gc_stats['total_s'],6)]
            stats['after']=[gc.get_freeze_count(), bool(live and live[0]() is not None)]
            finish('queue_plus_execute',marks[0])
            assert len(rt.pending)==1
            keep('result',result)

        with patch.object(history,'_event',observe):
            if mode=='plain':
                marks.append(start())
                started.set()
                await confirm()
                outcome='plain'
            elif mode=='rejected':
                stale=asyncio.create_task(reject())
                outcome=await verify()
                await stale
                assert stats['rejected'] and outcome=='complete-before-execute'
                assert observed==(42 if tag[0]=='A' else 46)
                assert not app.state.active_read.lock.locked()
                await confirm()
            else:
                assert mode in ('overlap','mid')
                write=asyncio.create_task(confirm())
                outcome=await verify()
                await write
        stats['outcome']=outcome
        print('OUTCOME',tag,outcome,flush=True)
        expected='plain' if mode=='plain' else ('stale-rejected' if mode in ('overlap','mid') else 'complete-before-execute')
        assert outcome==expected
        stats['released']=not live or live[0]() is None
        if mode in ('overlap','mid'):
            assert stats['event_at_entry']==(tag[0]=='A')
        assert stats['released']
        print("DETAIL",tag,stats['before'],stats['gc'],stats['after'],stats['released'],flush=True)
        current=json.loads((await routes['active']()).body)
        assert not current['data']['saved']
        expected=gen2_admin.TourSaveRequest(expected_draft_version=rt.draft_version,expected_calendar_tour_fingerprint=rt.tour_fingerprint)
        begin=start()
        with patch.object(gen2_admin,'uuid4',return_value=UUID(hex=revision.split('-')[-1])):
            receipt=await routes['save'](request(current),expected)
        finish('save',begin)
        assert receipt['saved_revision']['revision_id']==rt.head_id==revision
        assert [rt.head_id,rt.head_root,len(rt.header['steps'])]==oracle[23]
        keep('committed',game.state_hashes(rt))
        keep('lineage',lineage(rt.store,run,branch))
        stats['bytes_wal']=Path(str(db)+'-wal').stat().st_size
    stats['bytes_saved']=db.stat().st_size

async def reopen():
    begin=start()
    app=gen2_admin.create_gen2_admin_app(db,run,branch)
    routes={r.name:r.endpoint for r in app.routes if hasattr(r,'endpoint')}
    async with app.router.lifespan_context(app):
        rt=app.state.gen2
        rt.store.db.set_trace_callback(trace)
        finish('restart',begin)
        assert rt.head_id==revision and not rt.pending
        assert game.canonical_hash(game.state_hashes(rt))==stats['proof']['committed']
        active=json.loads((await routes['active']()).body)
        begin=start()
        found=json.loads((await routes['verified'](active['snapshot'])).body)
        finish('complete_serial',begin)
        assert found['complete_edition_history'] and len(found['data']['edition_evidence'])>=7
        keep('verified',found['data'])
        begin=start()
        again=json.loads((await routes['verified'](active['snapshot'])).body)
        finish('warm',begin)
        assert again==found
        check=rt.store.db.execute('PRAGMA integrity_check').fetchall()
        assert check==[('ok',)]

def restore():
    with closing(L5Store(db,run_id=run)) as store:
        store.db.set_trace_callback(trace)
        begin=start()
        rechecked=replay_audit(store,run,branch,from_anchor=False)
        finish('replay',begin)
        assert rechecked['anchor']=='not-used' and rechecked['head']==revision
        assert rechecked['steps']==49 and rechecked['revisions']==23
        keep('replay',rechecked)
        with closing(L5Runtime.open(store,run,branch,semantic=True)) as rt:
            begin=start()
            rt.restore(prior['state']['head'],'overlap-restore')
            finish('restore',begin)
            restored=game.state_hashes(rt)
            assert all(restored[k]==v for k,v in prior['state'].items() if k not in ('head','root'))
            keep('restored',restored)
        with closing(L5Runtime.open(store,run,branch,semantic=True)) as rt:
            assert game.state_hashes(rt)==restored and not rt.pending
    stats['bytes_restore']=db.stat().st_size

if operation=='measure': asyncio.run(measure())
elif operation=='reopen': asyncio.run(reopen())
elif operation=='restore': restore()
else: raise RuntimeError(operation)
stats.setdefault('sql',{})[operation]=dict(sql)
report.write_text(json.dumps(stats))
print('RESULT',tag,operation,json.dumps(stats['proof']),flush=True)
