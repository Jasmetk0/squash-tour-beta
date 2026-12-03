"""Experiment 03, round 2: compare actual canonical-text modules, no engine claim."""
import argparse
import hashlib
import importlib.util
import json
import platform
import resource
import time
import sys
from pathlib import Path


def load(path):
    spec = importlib.util.spec_from_file_location('canonical_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def fixture(n, steps, mode):
    events = [{'week': i, 'players': [{'id': j, 'form': (i*31+j)%97/7}
               for j in range(24)], 'note': 'r'*240} for i in range(n)]
    world = {'players': [{'id': i, 'name': f'P{i}', 'pad': 'w'*40} for i in range(500)]}
    for i in range(steps+1):
        if mode == 'mixed' and i > 0 and i % 3 != 1:
            # Change a nested record in a previously relocated history. Alternate
            # positive/negative length deltas and append an event once.
            k = (i*97) % n
            events[k] = dict(events[k], note='q'*(241+i), week=10000+i)
            if i == 5:
                events.append(dict(events[0], week=99999))
        yield canonical({'before': 'q'*((i*37)%109), 'content': {'checkpoint': {
            'state': {'events': events, 'root': {'pad': 'r'*20000}}},
            'world': world, 'escaped': 'é'*20000}, 'run': {'week': i}})


def locate(value, path):
    for key in path:
        value = value[key]
    return value


def exercise(mod, texts, paths, workload):
    previous = None
    proof = None
    output_count = 0
    for text in texts:
        with mod.operation_proof_scope():
            proof = mod.verify_canonical_text(text, proof)
            assert proof is not None
            if workload == 'read':
                decoded = mod.decode_sharing(proof, previous)
                for p in paths:
                    mod.span(proof, p)
                    mod.span_canonical_hash(proof, p)
                    output_count += 1
                previous = (proof, decoded)
    return output_count


def verify(mod, texts, paths):
    previous = None
    digest = hashlib.sha256()
    count = 0
    invalid_count = 0
    for text in texts:
        ref = previous[0] if previous else None
        proof = mod.verify_canonical_text(text, ref)
        assert proof is not None
        expected = json.loads(text)
        decoded = mod.decode_sharing(proof, previous)
        assert decoded == expected
        for path in paths:
            expected_span = canonical(locate(expected, path))
            assert mod.span(proof, path) == expected_span, path
            expected_hash = None if '\\u' in expected_span else hashlib.sha256(expected_span.encode()).hexdigest()
            actual_hash = mod.span_canonical_hash(proof, path)
            assert actual_hash == expected_hash, path
            digest.update(expected_span.encode());digest.update(str(actual_hash).encode())
            count += 1
        # Corrupt original bytes relative to the preceding valid reference, not
        # just relative to the text itself. Include an interior history edit.
        first = text.find('"week":')
        malformed = [text+' ', text.replace(':', ': ', 1),
                     text[:first+7]+'0'+text[first+7:],
                     text[:first+7]+' '+text[first+7:]]
        for bad in malformed:
            assert bad != text and mod.verify_canonical_text(bad, ref) is None
            invalid_count += 1
        previous = (proof, decoded)
    return count, invalid_count, digest.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--module', required=True)
    p.add_argument('--n', type=int, default=600)
    p.add_argument('--steps', type=int, default=9)
    p.add_argument('--mode', choices=['shift','mixed'], default='mixed')
    p.add_argument('--workload', choices=['prove','read'], default='prove')
    p.add_argument('--verify', action='store_true')
    p.add_argument('--jsonl', help='Optional canonical JSON payload per line, chronological')
    p.add_argument('--paths', help='JSON array of existing layout paths for real fixture')
    a = p.parse_args()
    mod = load(a.module)
    # Remove the old commit's independent streaming-hash policy from this A/B.
    # Same small-text full buffer code path, even if a future fixture is larger.
    if hasattr(mod, '_MAX_HASH_BUFFER_CHARS'):
        mod._MAX_HASH_BUFFER_CHARS = sys.maxsize
    texts = Path(a.jsonl).read_text().splitlines() if a.jsonl else list(fixture(a.n,a.steps,a.mode))
    path = ('content','checkpoint','state','events')
    paths = [tuple(x) for x in json.loads(a.paths)] if a.paths else [path, path+(0,),path+(a.n//2,),path+(a.n-1,),('content','world'),('content','escaped'),('run',)]
    if a.verify:
        count, invalid, digest = verify(mod,texts,paths)
        print(json.dumps({'module':a.module,'mode':a.mode,'proofs':len(texts),'spans_and_hashes':count,'invalid_rejections':invalid,'digest':digest}))
        return
    wall, cpu = time.perf_counter(),time.process_time()
    outputs = exercise(mod,texts,paths,a.workload)
    wall,cpu = time.perf_counter()-wall,time.process_time()-cpu
    print(json.dumps({'module':a.module,'mode':a.mode,'workload':a.workload,'proofs':len(texts),'characters':sum(map(len,texts)), 'wall_s':wall,'cpu_s':cpu,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'outputs':outputs,'python':platform.python_version()}))


if __name__ == '__main__':
    main()
