"""Exercise mixed RNG operations and benchmark the adapter against exact RNG source."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import resource
import struct
import sys
import time
from contextlib import nullcontext

from native_adapter import installed


def mixed(cls, scope, seed):
    r = cls(seed)
    out = [r.random(), r.derive(scope, 'x', 1).value, r.uniform(-5., 8.), r.randint(-5, 23), r.choice(list('abcde'))]
    items = list(range(11))
    r.shuffle(items)
    out.append(items)
    child = r.branch(scope, 'a', 13)
    out.extend([child.uniform(8., -1.), child.random(), child.randint(1, 100)])
    another = r.branch(scope, 'b')
    out.extend([another.randint(0, 100), another.random(), another.uniform(0., 1.)])
    # First native draw followed by direct access to the underlying generator.
    leaf = r.branch(scope, 'c')
    out.extend([leaf.random(), leaf._random.getrandbits(79), leaf.random()])
    return out


def verify(cls, scope):
    source = random.Random(19085)
    seeds = [0, 1, -1, 1 << 128, -(1 << 200), (1 << 128)-1] + [source.getrandbits(128) for _ in range(10000)]
    expected = [mixed(cls, scope, s) for s in seeds]
    with installed(cls):
        actual = [mixed(cls, scope, s) for s in seeds]
    assert actual == expected
    print(json.dumps({'mixed_seed_count': len(seeds), 'digest': hashlib.sha256(json.dumps(actual,separators=(',',':')).encode()).hexdigest()}))


def workload(cls, scope, mixed_work):
    h = hashlib.sha256()
    n = 0
    for match in range(24):
        root = cls(1000 + match*7919).branch(scope, f'bench-{match}')
        for si in range(1,4):
            s = root.branch(scope,'set',si)
            for rally in range(20):
                d = s.branch(scope,'rally-detail',rally)
                for segment in range(6):
                    node = d.branch(scope,'segment',segment)
                    for i, name in enumerate(('closure','transition','pace','duration')):
                        leaf = node.branch(scope,name)
                        value = leaf.random() if i<2 else leaf.uniform(.25,1.75)
                        h.update(struct.pack('>d',value)); n += 1
                        if mixed_work and (segment+i)%4==0:
                            h.update(struct.pack('>d',leaf.random())); n += 1
    return {'draws': n,'digest': h.hexdigest()}


def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=('verify','baseline','native')); p.add_argument('--repo-root',type=Path,required=True); p.add_argument('--mixed',action='store_true'); a=p.parse_args()
    sys.path.insert(0,str(a.repo_root.resolve()/'src'))
    from beta_engine.core.rng import DeterministicRng
    from beta_engine.core.types import SeedScope
    if a.mode=='verify':
        verify(DeterministicRng, SeedScope.MATCH); return
    wall,cpu=time.perf_counter(),time.process_time()
    with installed(DeterministicRng) if a.mode=='native' else nullcontext():
        r=workload(DeterministicRng,SeedScope.MATCH,a.mixed)
    print(json.dumps({'mode':a.mode,'mixed':a.mixed,**r,'wall_s':time.perf_counter()-wall,'cpu_s':time.process_time()-cpu,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))

if __name__=='__main__': main()
