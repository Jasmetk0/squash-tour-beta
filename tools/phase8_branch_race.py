"""Branch isolation reproducer for two disposable copies of the same clean, synthetic Run."""
import os
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import time

from tools.phase6_interleave import execute
from beta_engine.experiment_gen2.internal import migrate
from beta_engine.experiment_gen2.l5audit import lineage, replay_audit
from beta_engine.experiment_gen2.ledger import G2IntegrityError, G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from tests.api.test_calendar_global_slots import ready, copy_database
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_saved_revision_history_api import ApiServer

private=Path(os.environ["RUNNER_TEMP"])/"proof"
mode=sys.argv[1]
fixed=mode=="candidate"
seed=private/"seed.db"


def init():
    private.mkdir()
    source=private/"native.db"
    with ApiServer(database_url="sqlite:///"+source.as_posix()) as server:
        ready(server, width=8)
        head=inspect(server)["saved_head_revision_id"]
    migrate(source,seed,run_id="run",branch_id="branch",expected_head=head)


def owner():
    path=private/f"owner-{mode}.db"
    copy_database(seed,path)
    with closing(L5Store(path)) as store:
        with closing(L5Runtime.open(store,"run","branch")) as rt:
            rt.fork("alternate","fork-1")
        sibling=store.branch_head("run","alternate")
        store.db.execute("UPDATE l5_branches SET head_revision_id=?, head_root=? WHERE branch_id='branch'",sibling)
        rejected=[]
        try:
            with closing(L5Runtime.open(store,"run","branch")) as selected:
                assert selected.header["branch_id"]=="alternate"
        except G2IntegrityError:
            rejected.append("open")
        try:
            assert lineage(store,"run","branch")[-1]==sibling
        except G2IntegrityError:
            rejected.append("audit")
        assert rejected==(["open","audit"] if fixed else [])
        print("SIBLING",mode,"rejected_by",json.dumps(rejected),flush=True)


def draft():
    path=private/f"draft-{mode}.db"
    copy_database(seed,path)
    with closing(L5Store(path)) as a, closing(L5Store(path)) as b:
        with closing(L5Runtime.open(a,"run","branch")) as stale:
            base=stale.head_id
            with closing(L5Runtime.open(b,"run","branch")) as other:
                execute(other)
                cp=other.cp_fp
            journal=a.db.execute("SELECT * FROM l5_drafts").fetchall()
            assert len(journal)==1 and not stale.pending
            rejected=[]
            try:
                stale.fork("second","fork-2")
            except G2ConflictError as ex:
                assert "Working Draft" in str(ex)
                rejected.append("fork")
            try:
                stale.restore(base,"restore-1")
            except G2ConflictError as ex:
                assert "Working Draft" in str(ex)
                rejected.append("restore")
            assert rejected==(["fork","restore"] if fixed else [])
            assert a.db.execute("SELECT * FROM l5_drafts").fetchall()==journal
            assert not a.db.in_transaction
        with closing(L5Runtime.open(b,"run","branch")) as result:
            print("JOURNAL",mode,"rejected_ops",json.dumps(rejected),"recovery",json.dumps(result.recovery),
                  "saved_head_unchanged",result.head_id==base,flush=True)
            if fixed:
                assert result.head_id==base and len(result.pending)==1
                assert result.recovery["status"]=="recovered" and result.cp_fp==cp
                result.save("after-conflict")
                checked=replay_audit(a,"run","branch",from_anchor=False)
                assert checked["head"]=="after-conflict" and checked["steps"]==1
                print("AUDIT",json.dumps(checked),flush=True)
            else:
                assert result.head_id=="restore-1" and not result.pending
                assert result.recovery["status"]=="rejected"
                assert a.db.execute("SELECT * FROM l5_drafts").fetchall()==journal


if mode=="init":
    init()
else:
    assert mode in ("original","candidate")
    owner()
    draft()
