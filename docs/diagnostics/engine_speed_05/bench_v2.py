"""One-shot kernel comparison on real core/rng.py; not a match benchmark."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import random
import resource
import struct
import sys
import time

MASK = (1 << 64)-1
MODES = ('baseline','direct','scratch','native-v1','native-v2')


def native(name):
    lib = ctypes.CDLL(str(Path(__file__).with_name(name)))
    lib.prepare()
    f = lib.first_random
    f.argtypes = [ctypes.c_uint64,ctypes.c_uint64]
    f.restype = ctypes.c_double
    return f


def verify():
    f = native('mt_first_v2.so')
    r = random.Random(44)
    seeds = [0,1,(1<<128)-1] + [x for b in (32,64,96) for x in ((1<<b)-1,1<<b,(1<<b)+1)]
    seeds.extend(r.getrandbits(b) for b in (32,64,96,128) for _ in range(25000))
    for s in seeds:
        assert struct.pack('d', f(s & MASK, s >> 64)) == struct.pack('d',random.Random(s).random()), s
    print(json.dumps({'bitwise_equal_seeds': len(seeds)}))


def work(mode, cls, scope):
    f = native('mt_first.so' if mode=='native-v1' else 'mt_first_v2.so') if mode.startswith('native') else None
    scratch = random.Random(0) if mode=='scratch' else None
    h = hashlib.sha256()
    n = 0
    for m in range(24):
        root = cls(1000+m*7919).branch(scope,f'bench-{m}')
        for si in range(1,4):
            s = root.branch(scope,'set',si)
            for rally in range(20):
                d = s.branch(scope,'rally-detail',rally)
                for seg in range(6):
                    node = d.branch(scope,'segment',seg)
                    for name, interval in (('closure',None),('transition',None),('pace',(.25,1.75)),('duration',(.5,8.0))):
                        if mode=='baseline':
                            leaf = node.branch(scope,name)
                            value = leaf.random() if interval is None else leaf.uniform(*interval)
                        else:
                            seed = node.derive(scope,name).value
                            if mode=='direct':
                                value = random.Random(seed).random()
                            elif mode=='scratch':
                                scratch.seed(seed)
                                value = scratch.random()
                            else:
                                value = f(seed & MASK,seed >> 64)
                            if interval is not None:
                                value = interval[0]+(interval[1]-interval[0])*value
                        h.update(struct.pack('>d',value)); n += 1
    return {'draws':n,'digest':h.hexdigest()}


def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=(*MODES,'verify')); p.add_argument('--repo-root',type=Path,required=True); a=p.parse_args()
    sys.path.insert(0,str(a.repo_root.resolve()/'src'))
    from beta_engine.core.rng import DeterministicRng
    from beta_engine.core.types import SeedScope
    if a.mode=='verify':
        verify(); return
    wall,cpu=time.perf_counter(),time.process_time()
    result=work(a.mode,DeterministicRng,SeedScope.MATCH)
    print(json.dumps({'mode':a.mode,**result,'wall_s':time.perf_counter()-wall,'cpu_s':time.process_time()-cpu,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))

if __name__=='__main__': main()
