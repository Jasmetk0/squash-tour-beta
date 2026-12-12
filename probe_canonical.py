"""A computes every digest and checks the proposed key. B reuses it only for identical private v1/v2 result objects."""
import os, time, hashlib
from collections import Counter
from beta_engine.domain.replay_scope import active_memo, identity_value
from beta_engine.domain.run_packages import canonical_hash

trace = hashlib.sha256()
counts = Counter()
cpu_cost = Counter()
mode = os.environ.get('MODE', 'A')

def measured(value):
    memo = active_memo()
    # The A leg computes every value even for a repeated projection. Compare
    # every such value before drawing any conclusion about the identity key.
    start=time.process_time()
    if memo is not None:
        known = memo.setdefault("w4_audit", {})
        old = known.get(id(value))
        if old is not None:
            assert old[0] is value
        kind = 'repeat' if old else 'first'
        if mode == 'B':
            digest = identity_value(value, 'w4_canonical_result',
                lambda: canonical_hash(value.model_dump(mode="json")))
        else:
            digest = canonical_hash(value.model_dump(mode="json"))
        if old:
            assert old[1] == digest
        else:
            known[id(value)]=(value,digest)
    else:
        kind='outside'
        digest=canonical_hash(value.model_dump(mode="json"))
    cpu_cost[kind]+=time.process_time()-start
    counts[kind]+=1
    trace.update(digest.encode('ascii'))
    return digest
