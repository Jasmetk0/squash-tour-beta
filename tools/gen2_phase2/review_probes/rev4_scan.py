import sys,os,json,glob,shutil,sqlite3,hashlib,gc,weakref,zlib
from contextlib import closing
from pathlib import Path
tag=sys.argv[1]; os.umask(0o077)
os.environ.setdefault("SQUASH_GEN2_PROFILE","fast")
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from starlette.testclient import TestClient
from beta_engine.api.gen2_managed_admin import create_managed_admin_app
import beta_engine; print(beta_engine.__file__, file=sys.stderr)
info=json.load(open('/tmp/rev4/base/info.json')); run=info['run']['run_id']
A,B='synthetic-portfolio-a','synthetic-portfolio-b'
def fresh(name):
    dst=Path('/tmp/rev4/w-'+tag+'-'+name); shutil.rmtree(dst,ignore_errors=True)
    src=Path('/tmp/rev4/base/owned')
    for p in src.rglob('*'):
        q=dst/p.relative_to(src)
        if p.is_dir() : q.mkdir(parents=True,exist_ok=True)
        elif p.suffix=='.sqlite':
            q.parent.mkdir(parents=True,exist_ok=True)
            with closing(sqlite3.connect(f'file:{p}?mode=ro',uri=True)) as a, closing(sqlite3.connect(q)) as b: a.backup(b)
            os.chmod(q,0o600)
    return dst, next(dst.glob('runs/*/career.sqlite'))
def client(root):
    app=create_managed_admin_app(root,port=14285)
    return app,TestClient(app,base_url='http://127.0.0.1:14285',raise_server_exceptions=False)
V=f"/viewer/gen2/runs/{run}/edition-scores?edition_id="
def get(c,url):
    r=c.get(url); return r.status_code, (r.json() if r.status_code<500 else r.text)
def career(app): return app.state.active[1].state.gen2
def page(c,e,o,l=1,rev=None): return get(c,f"{V}{e}&offset={o}&limit={l}"+(f"&revision_id={rev}" if rev else ""))
def rows(path):
    with closing(sqlite3.connect(f'file:{path}?mode=ro',uri=True)) as q: return q.execute("select digest,body from l5_blobs order by digest").fetchall()
