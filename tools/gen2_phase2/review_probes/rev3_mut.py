import subprocess,sys,pathlib
R=pathlib.Path("/tmp/rev3/repo"); b="src/beta_engine/"
I=b+"domain/tournaments/inspection_inputs.py";A=b+"experiment_gen2/l5audit.py";L=b+"experiment_gen2/runtime_l5.py"
M=[("end settle removed",A,"    rt.settle_matches()\n    rt.close()","    rt.close()"),
("weekly release removed",A,"                rt.settle_matches(unused=True)\n","                pass\n"),
("settles flag not set",A,"rt._replay = rt._settles_matches = True","rt._replay = True"),
("settle_matches no-op",L,"            memo.release_unused() if unused else memo.settle()","            pass"),
("runtime never deferred",L,"deferred=mode == \"1\" and self._replay and self._settles_matches","deferred=False"),
("deferred for every replay",L,"self._replay and self._settles_matches)","self._replay)"),
("deferred for live too",L,"deferred=mode == \"1\" and self._replay and self._settles_matches","deferred=mode == \"1\""),
("guard identity unchecked",I,"held[2] is guard and ",""),
("length unchecked",I,"len(held[0]) == len(matches)\n                and ",""),
("same first object only",I,"all(a is b for a, b in zip(held[0], matches))","held[0][0] is matches[0]"),
("equality not identity",I,"all(a is b for a, b in zip(held[0], matches))","all(a == b for a, b in zip(held[0], matches))"),
("hold drops old uncompared",I,"            self._release(key)\n            self._held[key] =","            self._held[key] ="),
("hit does not hold",I,"            self._hold(key, matches, known[2], guard)\n",""),
("hit not marked used",I,"            self._used.add(key)\n        else:","            pass\n        else:"),
("only first match compared",I,"for row, expected in zip(matches, guards)):","for row, expected in list(zip(matches, guards))[-1:]):"),
("evict uncompared",I,"self._release(self._entries.popitem(last=False)[0])","self._held.pop(self._entries.popitem(last=False)[0], None)"),
]
T=sys.argv[1:]
for n,f,a,c in M:
    p=R/f; s=p.read_text(); assert s.count(a)==1,(n,s.count(a))
    p.write_text(s.replace(a,c))
    try:
        r=subprocess.run([sys.executable,"-m","pytest","-q","-x","-p","no:cacheprovider","--deselect","tests/experiment_gen2/test_gen2_terminal_digest_reuse.py::test_other_objects_are_compared_at_once_even_when_deferred[binary]",*T],cwd=R,env={"PYTHONPATH":"src:.","PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"},capture_output=True,text=True)
        print("SURVIVED" if r.returncode==0 else "killed  ",n)
    finally: p.write_text(s)
