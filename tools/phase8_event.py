"""Private cost probe only. All three arms compute real unchanged MatchEngine results."""
import collections,contextlib,hashlib,os,resource,sys,time,json
from types import SimpleNamespace
from unittest.mock import patch
from pydantic_core import to_json
from beta_engine.experiment_gen2.native_encoding import configured_writer,active_writer
from beta_engine.domain.matches import content_hash as ch,stamina,timeline,rallies
from tests.domain.test_match_engine_performance_equivalence import _match

sha=ch.canonical_sha256
make=ch.create_with_validated_hash
check=ch.hash_check_deferred
count=collections.Counter()
cache={}


def encode(data):
    key=to_json(data,by_alias=False,inf_nan_mode='constants')
    if key in cache:
        count['repeated']+=1
        return cache.pop(key)
    value=sha(data)
    cache[key]=value
    count["first"]+=1
    return value


def create(cls,fields,name,compute):
    item=make(cls,fields,name,compute)
    cache[id(item)]=(item,to_json(item,by_alias=False,inf_nan_mode='constants'))
    count['created']+=1
    return item


def repeated(item):
    if check(item):
        return True
    previous=cache.pop(id(item),None)
    if previous and item is previous[0] and previous[1]==to_json(item,by_alias=False,inf_nan_mode='constants'):
        count["same"]+=1
        return True
    return False


def measure(which):
    stats={}
    times=[]
    digests=[]
    start_cpu=time.process_time()
    start=time.monotonic()
    with contextlib.ExitStack() as stack:
        stack.enter_context(active_writer(configured_writer(SimpleNamespace(serial_encoding_stats=stats))))
        for m in (stamina,timeline,rallies):
            if which=='B':
                stack.enter_context(patch.object(m,'canonical_sha256',encode))
            if which=='C':
                stack.enter_context(patch.object(m,'create_with_validated_hash',create))
                stack.enter_context(patch.object(m,'hash_check_deferred',repeated))
        for i in range(32):
            cache.clear()
            before=time.monotonic()
            _,result=_match(4242+i)
            times.append(time.monotonic()-before)
            digests.append(hashlib.sha256(result.model_dump_json().encode()).hexdigest())
        cache.clear()
    elapsed=time.monotonic()-start
    cpu=time.process_time()-start_cpu
    print('EVENT8',json.dumps(dict(mode=os.environ['G2_CPP_CANONICAL'],arm=which,seconds=sum(times),cpu=cpu,wall=elapsed,
          count=dict(count),writer=stats,peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          proof=hashlib.sha256(''.join(digests).encode()).hexdigest())))

if __name__=="__main__":
    measure(sys.argv[1])
