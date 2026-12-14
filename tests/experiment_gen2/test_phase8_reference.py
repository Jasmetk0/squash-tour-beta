"""Independent command-line processes and isolated synthetic reference vault."""
from contextlib import closing
import json
import os
import sqlite3
import subprocess
import sys

import pytest

from tools import phase8_reference as cli

pytestmark = pytest.mark.smoke


def _run(path, *args, fail=False):
    env = {k:v for k,v in os.environ.items() if not k.startswith(("SQUASH_DRIVE_", "SQUASH_REFERENCE_"))}
    result = subprocess.run([sys.executable,"-m","tools.phase8_reference","--trust",path/"trust",
                             "--vault",path/"vault",*args],capture_output=True,env=env,timeout=240)
    if fail:
        assert result.returncode != 0
        return
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_separate_cli_processes_and_save_after_local_restore(tmp_path):
    from tests.experiment_gen2 import test_phase6_checkpoint as live

    work, cache = tmp_path/"work", tmp_path/"cache"
    work.mkdir(mode=0o700)
    cache.mkdir(mode=0o700)
    source = live._native(tmp_path)
    with closing(sqlite3.connect(source)) as db:
        head, root = live._pointer(db)
    before, after = tmp_path/"before", tmp_path/"after"
    first = live.cli("create",source,before,*live.OWNER,"--saved-head",head,"--root",root)
    next_one = live._capture_live(source,after)
    assert _run(tmp_path,"init-local")["initialized"]
    _run(tmp_path,"init-local",fail=True)
    assert _run(tmp_path,"list-local") == {"references":[]}
    sizes = []
    for name, archive, receipt, args in (
        ("demo/before", before, first, []),
        ("demo/after", after, next_one, ["--previous","demo/before"]),
    ):
        file = tmp_path/(archive.name+".json")
        file.write_text(json.dumps(receipt))
        planned = _run(tmp_path,"save-local",name,archive,file,"--work",work,*args,"--dry-run")
        assert planned["dry_run"] and name not in _run(tmp_path,"list-local")["references"]
        sizes.append(_run(tmp_path,"save-local",name,archive,file,"--work",work,*args))
        assert not sizes[-1]["dry_run"] and sizes[-1] == {**planned, "dry_run": False}
    assert _run(tmp_path,"list-local") == {"references":["demo/after","demo/before"]}
    target = tmp_path/"resume.db"
    result = _run(tmp_path,"restore-local","demo/after",target,"--cache",cache)
    assert result == {"restored":True,"replayed":True}
    digest = cli.packs.cp._sha(target)
    assert digest == cli.packs.cp._sha(after/"career.sqlite")
    _run(tmp_path,"restore-local","demo/after",target,"--cache",cache,fail=True)
    assert cli.packs.cp._sha(target) == digest
    live._continue(target,next_one)
    old = tmp_path/"earlier.db"
    _run(tmp_path,"restore-local","demo/before",old,"--cache",cache)
    assert cli.packs.cp._sha(old) == cli.packs.cp._sha(before/"career.sqlite")
    assert cli.packs.cp._sha(after/"career.sqlite") == digest
    vault = tmp_path/"vault"/"objects"
    assert sum(p.stat().st_size for p in vault.iterdir()) == sum(r["new_bytes"] for r in sizes)
    print("P8CLI",json.dumps(dict(cold=True,replayed=True,continued=True,restart=True,exact=2,
                                    files=len(list(vault.iterdir())),stages=sizes,network=False)))


def test_no_shared_authority_and_no_id_path_traversal(tmp_path):
    state = tmp_path/"trust"
    with pytest.raises(ValueError):
        cli.initialize(state,state)
    cli.initialize(tmp_path/"vault",state)
    vault = cli.Vault(tmp_path/"vault")
    with pytest.raises(ValueError):
        vault.get("../outside",32)
    fid = vault.reserve()
    vault.put(b"checked",file_id=fid)
    with pytest.raises(ValueError):
        vault.put(b"changed",file_id=fid)
    assert vault.get(fid,10) == b"checked"
