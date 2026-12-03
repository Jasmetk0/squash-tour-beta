"""Local check of the AST transform; not a MatchEngine equivalence test."""
import ast
import sys
from pathlib import Path
from match_ab import FirstDraws, first_helpers

sys.path.insert(0, str(Path(sys.argv[1]).resolve()/'src'))
from beta_engine.core.rng import DeterministicRng
from beta_engine.core.types import SeedScope

src = '''
def work(r):
    a = r.branch(scope, 'a').random()
    b = r.branch(scope, 'b').uniform(-4., 7.)
    c = r.branch(scope, 'c').randint(1, 4)
    d = r.branch(scope, 'd')
    e = r.branch(scope, 'e').uniform(*(-4., 7.))
    return a,b,c,d.random(),d.random(),e
'''
base = {'scope': SeedScope.MATCH}
exec(src, base)
t = FirstDraws()
tree = ast.fix_missing_locations(t.visit(ast.parse(src)))
f, u = first_helpers()
ns = {'scope': SeedScope.MATCH, '_experiment05_random': f, '_experiment05_uniform': u}
exec(compile(tree, '<test>', 'exec'), ns)
assert len(t.sites) == 3
for seed in range(1000):
    assert ns['work'](DeterministicRng(seed)) == base['work'](DeterministicRng(seed))
print('Narrow transform: 1000 identical mixed results;', t.sites)
