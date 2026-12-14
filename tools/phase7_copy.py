"""Short API crossover on four independent SQLite copies. No changes to validator inputs."""
from collections import Counter
from contextlib import closing
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from beta_engine.api import deps
from beta_engine.domain.players.sporting import _SPORTING_ATTRIBUTE_COPY_MEMO_KEY as HINTS
from beta_engine.infrastructure.db import native_fork_source_projection as cache
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_native_season_archive_wide import ready,play_season_editions,inspect,ApiServer
from tests.api.test_calendar_tour_flow import command,execute,save_tour


def baseline(value, attribute_hints=None):
    memo={HINTS:dict(attribute_hints or {})}
    return deepcopy(value,memo),memo[HINTS]


def sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def measure():
    stats = dict(x.split(': ') for x in Path('/proc/self/io').read_text().splitlines())
    return time.perf_counter(),time.process_time(),int(stats["read_bytes"]),int(stats["write_bytes"])


def run(directory, turn):
    path=directory/(turn+'.db')
    origin=directory/'initial.db'
    counts=Counter()
    def identity(kind):
        counts[kind]+=1
        return kind+'-'+uuid5(NAMESPACE_URL,f'phase7-copy/{kind}/{counts[kind]}').hex
    if turn=='prepare':
        with ApiServer(database_url=f'sqlite:///{origin}') as server:
            ready(server,6,seasons=3)
            play_season_editions(server,("parallel-a","parallel-b"))
            assert inspect(server)['saved']
        return
    with closing(sqlite3.connect(origin.resolve().as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(path)) as dst:
        src.backup(dst)
    copy=baseline if turn.startswith("A") else cache._copy_decoded_value
    cost=[]
    def track(*args,**kw):
        start=time.perf_counter()
        value=copy(*args,**kw)
        cost.append(time.perf_counter()-start)
        return value
    with patch.object(deps,'_new_product_entity_id',identity),patch.object(cache,'_copy_decoded_value',track):
        with ApiServer(database_url=f'sqlite:///{path}') as server:
            first=inspect(server)
            cost.clear()
            start=measure()
            for _ in range(6):
                assert inspect(server)==first
            warm=measure()
            reads=len(cost)
            execute(server,command(first,"transition",name="after-copy"))
            save_tour(server)
            final=inspect(server)
            end=measure()
            assert final["saved"] and final["state"]["week"]["week"]==5
        with ApiServer(database_url=f'sqlite:///{path}') as server:
            assert inspect(server)==final
    with closing(sqlite3.connect(path)) as db:
        assert db.execute('pragma integrity_check').fetchall()==[('ok',)]
        revisions=db.execute("select revision_id,sequence,parent_revision_id,content_hash from branch_saved_revisions order by rowid").fetchall()
        nodes=db.execute("select digest from saved_revision_nodes order by digest").fetchall()
    def diff(a,b):return [round(x-y,5) for x,y in zip(a,b)]
    row=dict(turn=turn,warm=diff(warm,start),total=diff(end,start),operation=diff(end,warm),
             copy_reads=reads,copy_s=sum(cost[:reads]),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             start=sha(first),final=sha(final),history=sha(revisions),nodes=sha(nodes),count=len(revisions),bytes=path.stat().st_size)
    print("PAIR7",json.dumps(row),flush=True)
    (directory/(turn+'.json')).write_text(json.dumps(row))


if __name__=="__main__":
    os.environ[ENVIRONMENT_VARIABLE]="saved_v2"
    root=Path(os.environ["RUNNER_TEMP"])/'private-source-copies'
    root.mkdir(exist_ok=True,mode=0o700)
    run(root,sys.argv[1])
