"""Classify py-spy raw stacks of the HEAD replay into cost categories (leaf-upward first match)."""
import argparse, collections, pathlib, re
_ap = argparse.ArgumentParser(description=__doc__)
_ap.add_argument('path', type=pathlib.Path, help='py-spy raw (collapsed) stacks')
_ap.add_argument('root', nargs='?', help='plain substring of the root frame')
_args = _ap.parse_args()
path = _args.path.resolve(strict=True); root = _args.root
if not path.is_file():
    raise SystemExit(f'not a file: {path}')
RULES = [
  ("text proof / span hash of stored bytes", r"canonical_text\.py|canonical_span_resume|exact_text_digest|_proven_hash"),
  ("value comparison (__eq__)", r"__eq__ \(.*pydantic/main\.py"),
  ("fingerprint: canonical encode + SHA-256", r"fingerprint|canonical_hash|canonical_sha256|_content_hash|_event_hash|_hash_payload|_transition_hash|checkpoint_prefix_memo|\(encode\)|_canonical_bytes|hexdigest"),
  ("decode / strict parse of stored components", r"parse_\w*json|_parsed_global_part|_parse_\w+|decode_prevalidated|load_saved_\w+|_from_json|loads \(|model_validate_json|raw_decode"),
  ("match recomputation (MatchEngine)", r"/domain/matches/"),
  ("development / lifecycle / health / intake / ranking", r"develop_and_recover|calendar_sporting_week|sporting_intake|calendar_lifecycle|health|calendar_official|rankings/|birth|prospect|sporting\.py"),
  ("object construction / validation / copy", r"validate_python|__init__ \(.*pydantic|model_copy|model_construct|deepcopy|model_validate|model_dump"),
]
def name(f): return f
c = collections.Counter(); tot = 0
under_engine = 0
for line in path.read_text().splitlines():
    stack, _, n = line.rstrip().rpartition(" "); n = int(n)
    frames = stack.split(";")
    if root:
        idx = [i for i, f in enumerate(frames) if root in f]
        if not idx: continue
        frames = frames[idx[0]:]
    tot += n
    if any("MatchEngine.simulate" in f for f in frames): under_engine += n
    cat = "orchestration / other Python"
    for f in reversed(frames):
        hit = next((label for label, pat in RULES if re.search(pat, f)), None)
        if hit: cat = hit; break
    c[cat] += n
print(f"samples {tot}")
for k, v in c.most_common(): print(f"{v/tot*100:6.1f}%  {k}")
print(f"(inclusive under MatchEngine.simulate: {under_engine/tot*100:.1f}%)")
