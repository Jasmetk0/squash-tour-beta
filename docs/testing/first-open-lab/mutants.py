import subprocess,sys,shutil,os
base='.'
M=[("runtime_l5.py","                facts.prove_row(self.store, digest)\n","                pass\n"),
("archive_facts.py","        store._note_proof(digest, packed)\n",""),
("history_lookup.py","if facts is not None and whole:","if facts is not None:"),
("runtime_l5.py","known is not None and (identity_only or known.ordinal not in pending)","known is not None"),
("load_readers.py","        _store.assert_same_file()\n        return match_ids, _store","        return match_ids, _store"),
("history_lookup.py","                if other == digest:\n                    return text\n","                return text\n"),
("load_readers.py",'or os.environ.get("SQUASH_GEN2_FINALS_DIRECT_EVENTS") == "1"','')]
def run(i):
    d=f'/tmp/mutants/{i}'; shutil.rmtree(d,ignore_errors=True); shutil.copytree(base,d,ignore=shutil.ignore_patterns('.git','node_modules','web','docs'))
    if i<len(M):
        f,a,b=M[i]; p=f'{d}/src/beta_engine/experiment_gen2/{f}'; s=open(p).read(); assert s.count(a)==1,(i,s.count(a)); open(p,'w').write(s.replace(a,b))
    r=subprocess.run([sys.executable,'-m','pytest','-o','addopts=','-q','-p','no:cacheprovider',*[f'tests/experiment_gen2/test_{t}.py' for t in ('load_readers','archive_facts','ranking_archive_batch')]],cwd=d,capture_output=True,text=True)
    print(i,M[i][0] if i<len(M) else 'unchanged',[l[:150] for l in r.stdout.splitlines() if l.startswith('FAILED')][:3],r.stdout.splitlines()[-1],flush=True)
    shutil.rmtree(d)
from concurrent.futures import ThreadPoolExecutor
list(ThreadPoolExecutor(4).map(run,range(len(M)+1)))
