# Technická příloha k pokusům nad archivem

**Pouze k reprodukci v izolované kopii.** Textové rozdíly v této příloze se do enginu při spuštění nenačítají. [Vliv na výkon a omezení](GEN2_DEEP_LAB_20261229.md) a [měření po importu](GEN2_LAB_IMPORT_20261229.md) posuzujte společně s celkovou spotřebou paměti. Písmena pokusů označují změny proti jedinému kontrolnímu stromu. Zkoušejte vždy jednu variantu.

Výchozí kontrola používá `b5119e4afeb992cdc834b8361ee458e3f17c4d6b` z této větve. Rozdíly uvádějí úplné Git otisky zdrojových souborů před změnou i po ní. Lokální revize pokusů slouží ke spárování s měřením. Pro zopakování stačí kontrolní strom a text z této přílohy. Každý blok jsme aplikovali samostatně na kopii dotčených souborů a porovnali výsledek po bajtech s měřeným zdrojem.

## Příprava alternativního stromu

Z kořene laboratoře vyberte jedno písmeno. Příklad H měří návrhy čtení po Portable Full. Závislosti, nativní modul a přesně stejný soubor Saved připravte podle [hlavní zprávy](GEN2_DEEP_LAB_20261229.md). Nepoužívejte produkční kariéru. Následující příprava předpokládá Linux s již sestaveným nativním modulem v `$LAB`.

```bash
set -eu
LAB=$PWD
R=$(mktemp -d)
T=H
git worktree add --quiet --detach "$R/test" b5119e4afeb992cdc834b8361ee458e3f17c4d6b
python - "$T" "$R/change.diff" <<'PY'
from pathlib import Path
import sys
tag, name = sys.argv[1:]
page = Path('docs/testing/GEN2_LAB_REPRO_20261229.md').read_text()
token = '<!-- trial:' + tag + ' -->\n```diff\n'
if page.count(token) != 1: raise ValueError("Choose exactly one documented experiment")
fragment, marker, _ = page.split(token)[1].partition('\n```\n')
if not marker: raise ValueError("Unclosed experiment")
Path(name).write_text(fragment + '\n')
PY
git -C "$R/test" apply --check "$R/change.diff"
git -C "$R/test" apply "$R/change.diff"
cp "$LAB"/src/beta_engine/experiment_gen2/_g2_canonical.* "$R/test/src/beta_engine/experiment_gen2/"
export PYTHONPATH="$R/test/src:$LAB" PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
```

Měřidlo spusťte z `$LAB` zvlášť pro každé rameno. Pro kontrolu nahraďte jen první položku `PYTHONPATH` nezměněným `src` z kontrolní revize. Ověřte skutečnou cestu modulu pomocí `python -c 'from beta_engine.experiment_gen2 import history_lookup as h; print(h.__file__)'`. Pro H je druhé rameno v souborech JSON označené B. U kontrol délky fronty značí B samostatnou variantu. Ve výsledcích jsou u každé řady uvedeny vlastní pořadí a nastavení.

## H · Návrhy z adresáře segmentů při prázdném indexu zápasů

Lokální revize `03f57351db01f688a03958ad035d1e208ec2c54d`.

<!-- trial:H -->
```diff
diff --git a/src/beta_engine/experiment_gen2/history_lookup.py b/src/beta_engine/experiment_gen2/history_lookup.py
index 8a64dbb5683d792239101a92390feb9cac93a453..28eb2baca32321045156f01fefbc840404d24c63 100644
--- a/src/beta_engine/experiment_gen2/history_lookup.py
+++ b/src/beta_engine/experiment_gen2/history_lookup.py
@@ -68,5 +68,5 @@ def _segments(sink, seq):


-def _member(sink, seq, digest, key):
+def _read_segment(sink, seq, digest):
     body = json.loads(read(sink, digest))
     seq._check_segment(body)
@@ -75,4 +75,9 @@ def _member(sink, seq, digest, key):
             or not elements or start + len(elements) > seq.base):
         raise G2IntegrityError("Invalid history segment bounds")
+    return body
+
+
+def _member(sink, seq, digest, key):
+    body = _read_segment(sink, seq, digest)
     if key in body["keys"]:
         return body
diff --git a/src/beta_engine/experiment_gen2/load_readers.py b/src/beta_engine/experiment_gen2/load_readers.py
index c5b81dc801d5e4176ba0a3ee094dd4dfd710059b..c84894a309e7076f36a0bf67b9be8a43739f391b 100644
--- a/src/beta_engine/experiment_gen2/load_readers.py
+++ b/src/beta_engine/experiment_gen2/load_readers.py
@@ -91,4 +91,34 @@ def _children():


+def _unindexed_hints(rt, editions):
+    """Portable omits the locator cache. Suggest work from segment keys only.
+
+    A key identifies no particular event. Only the ordinary, complete
+    validation of each individual event can supply an answer to the load.
+    """
+    from beta_engine.experiment_gen2.history_lookup import _read_segment, _segments
+
+    seq = rt.closed["cp.events"]
+    latest = {}
+    for digest in _segments(rt.sink, seq):
+        body = _read_segment(rt.sink, seq, digest)
+        for key in body["keys"]:
+            if not key.startswith("match:"):
+                continue
+            match = key.removeprefix("match:")
+            edition, marker, suffix = match.rpartition(":main:R")
+            if marker and edition in editions:
+                number = suffix.partition("-")[0]
+                if number.isascii() and number.isdecimal():
+                    row = (int(number), match, digest)
+                    if edition not in latest or row > latest[edition]:
+                        latest[edition] = row
+        del body
+    hinted = {}
+    for _, match, segment in latest.values():
+        hinted.setdefault(segment, set()).add(match)
+    return hinted
+
+
 def _suggested(rt, facts, editions):
     """Unknown events up to the last match of these Editions, as ``{digest: segment}`` and what ends a segment."""
@@ -96,4 +126,5 @@ def _suggested(rt, facts, editions):

     hinted = {}
+    missing = set()
     for eid in editions:
         rows = rt.store.db.execute(
@@ -104,4 +135,10 @@ def _suggested(rt, facts, editions):
             _, key, segment = max(rounds)  # the last round is the final
             hinted.setdefault(segment, set()).add(key)
+        else:
+            missing.add(eid)
+    if (missing and not hinted
+            and reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB) > 1
+            and rt.store.db.execute("SELECT 1 FROM l5_index WHERE kind='match' LIMIT 1").fetchone() is None):
+        hinted = _unindexed_hints(rt, missing)
     waiting = {}
     for segment in rt.closed["cp.events"].segments(rt.store):
```

## B · Jeden pracovník a jedna následující událost

Lokální revize `1ee43a084969cb5244b1c0bdc6bc84eedf49ac61`.

<!-- trial:B -->
```diff
diff --git a/src/beta_engine/experiment_gen2/history_lookup.py b/src/beta_engine/experiment_gen2/history_lookup.py
index 8a64dbb5683d792239101a92390feb9cac93a453..a955712c234ab94feb3c2f11fd8f3e43f46cf865 100644
--- a/src/beta_engine/experiment_gen2/history_lookup.py
+++ b/src/beta_engine/experiment_gen2/history_lookup.py
@@ -33,5 +33,5 @@ def read(sink, digest):


-def read_all(sink, digests):
+def read_all(sink, digests, *, one_ahead=False):
     """``read`` of every digest in order, authenticating persisted texts slightly ahead."""
     digests = tuple(digests)
@@ -40,5 +40,7 @@ def read_all(sink, digests):
             yield read(sink, digest)
         return
-    with contextlib.closing(sink.store.iter_utf8_bytes(digests)) as stream:
+    stream = (sink.store.iter_utf8_bytes(digests, one_ahead=True)
+              if one_ahead else sink.store.iter_utf8_bytes(digests))
+    with contextlib.closing(stream):
         for _, raw in stream:
             text = raw.decode()
@@ -620,5 +622,5 @@ def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
         digest for digest in elements if facts.wanted_in_event(rt, select_model, digest, wanted) is None))
     queued = set(unknown)
-    with contextlib.closing(read_all(rt.sink, unknown)) as ahead:
+    with contextlib.closing(read_all(rt.sink, unknown, one_ahead=True)) as ahead:
         texts = zip(unknown, ahead)

diff --git a/src/beta_engine/experiment_gen2/l5store.py b/src/beta_engine/experiment_gen2/l5store.py
index d321864e8d762c8a596286cd9b93e0fcabe1b34d..aaa5d01ec073ae77e6a608c1561de1f2ff972558 100644
--- a/src/beta_engine/experiment_gen2/l5store.py
+++ b/src/beta_engine/experiment_gen2/l5store.py
@@ -347,5 +347,5 @@ class L5Store:
         return raw

-    def iter_utf8_bytes(self, digests):
+    def iter_utf8_bytes(self, digests, *, one_ahead=False):
         """``get_utf8_bytes`` of every digest in order, reading slightly ahead.

@@ -359,8 +359,12 @@ class L5Store:
         source = iter(digests)
         waiting = deque()
-        with ThreadPoolExecutor(max_workers=READ_AHEAD, thread_name_prefix="g2-l5-read") as pool:
+        # Large strict models keep the caller busy. Overlap one future body
+        # with validation, leaving the ordinary queue for other readers.
+        depth = min(READ_AHEAD, 2) if one_ahead else READ_AHEAD
+        workers = 1 if one_ahead else READ_AHEAD
+        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="g2-l5-read") as pool:
             try:
                 while True:
-                    while len(waiting) < READ_AHEAD:
+                    while len(waiting) < depth:
                         try:
                             digest = next(source, _END)
```

## C · Autentizované bajty místo převodu na text

Lokální revize `4012d57c46984ecb6502ab76d6f3af1e60fc56d9`.

<!-- trial:C -->
```diff
diff --git a/src/beta_engine/experiment_gen2/history_lookup.py b/src/beta_engine/experiment_gen2/history_lookup.py
index 8a64dbb5683d792239101a92390feb9cac93a453..e2e82cd0db3192c5cec83992fae00ad1ac530010 100644
--- a/src/beta_engine/experiment_gen2/history_lookup.py
+++ b/src/beta_engine/experiment_gen2/history_lookup.py
@@ -33,6 +33,11 @@ def read(sink, digest):


-def read_all(sink, digests):
-    """``read`` of every digest in order, authenticating persisted texts slightly ahead."""
+def read_all(sink, digests, *, event_bytes=False):
+    """Read and authenticate each row in order.
+
+    Only the strict event reader can opt into the original bytes. SQLite rows
+    are still verified as UTF-8 before delivery. A dispatcher miss, single
+    lookup or pending batch keeps the original text path.
+    """
     digests = tuple(digests)
     if len(digests) < 2 or sink.pending:
@@ -42,5 +47,5 @@ def read_all(sink, digests):
     with contextlib.closing(sink.store.iter_utf8_bytes(digests)) as stream:
         for _, raw in stream:
-            text = raw.decode()
+            text = raw if event_bytes and _hinted_event_model(raw) else raw.decode()
             del raw  # these texts can exceed 100 MB, keep one form of it
             yield text
@@ -266,6 +271,19 @@ def _hinted_event_model(text):
 def decode_event(text, select_model):
     """Use canonical member order as a parser hint only, never as schema evidence."""
+    from pydantic import ValidationError
+
     model = _hinted_event_model(text) or select_model(json.loads(text))
-    event = model.model_validate_json(text)
+    try:
+        event = model.model_validate_json(text)
+    except ValidationError as exc:
+        # A syntax error exposes the whole input, unlike a field error.
+        # Keep the original JSON-serializable diagnostic without validating
+        # twice or constructing text on successful reads.
+        if isinstance(text, bytes) and exc.error_count() == 1:
+            detail, = exc.errors(include_input=False, include_url=False)
+            if detail["type"] == "json_invalid" and not detail["loc"]:
+                detail["input"] = text.decode()
+                raise ValidationError.from_exception_data(exc.title, [detail], input_type="json") from None
+        raise
     if "schema_version" not in event.model_fields_set:
         raise G2IntegrityError("Closed event lacks an explicit schema version")
@@ -601,5 +619,5 @@ def _validated_event(rt, digest, wanted):


-def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
+def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only, verify_names):
     """``(digest, text, whole)`` of the events to decode, in history order.

@@ -620,5 +638,8 @@ def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
         digest for digest in elements if facts.wanted_in_event(rt, select_model, digest, wanted) is None))
     queued = set(unknown)
-    with contextlib.closing(read_all(rt.sink, unknown)) as ahead:
+    # Pydantic accepts the authenticated bytes directly. Keep text for
+    # alternate selectors and the independent match-name check.
+    binary = select_model is _event_model and not verify_names
+    with contextlib.closing(read_all(rt.sink, unknown, event_bytes=binary)) as ahead:
         texts = zip(unknown, ahead)

@@ -648,5 +669,5 @@ def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):


-def _group_texts(rt, groups, select_model, facts, *, named_only=False):
+def _group_texts(rt, groups, select_model, facts, *, named_only, verify_names):
     """The texts to decode per group, without events that were already strictly validated.

@@ -671,5 +692,5 @@ def _group_texts(rt, groups, select_model, facts, *, named_only=False):
             if facts is not None:
                 with contextlib.closing(_fact_texts(rt, elements, remaining, select_model, facts,
-                                                    named_only=named_only)) as texts:
+                                                    named_only=named_only, verify_names=verify_names)) as texts:
                     yield remaining, texts
                 continue
@@ -776,5 +797,5 @@ def grouped_matches(rt, match_ids, select_model, *, named_only=False):
         groups = {key: remaining for key, remaining in groups.items() if remaining}
     with contextlib.closing(_group_texts(rt, groups, select_model, facts,
-                                         named_only=named_only)) as readings:
+                                         named_only=named_only, verify_names=direct == "verify")) as readings:
         for remaining, texts in readings:
             collect(remaining, texts)
```

## D · Bajty a omezená fronta společně

Lokální revize `4ff9926f615af0c97efa54e30e7d1ffa1250a7ee`.

<!-- trial:D -->
```diff
diff --git a/src/beta_engine/experiment_gen2/history_lookup.py b/src/beta_engine/experiment_gen2/history_lookup.py
index 8a64dbb5683d792239101a92390feb9cac93a453..2e26dad59bfdb128e8f20f3afebe4454f75ceb0f 100644
--- a/src/beta_engine/experiment_gen2/history_lookup.py
+++ b/src/beta_engine/experiment_gen2/history_lookup.py
@@ -33,6 +33,11 @@ def read(sink, digest):


-def read_all(sink, digests):
-    """``read`` of every digest in order, authenticating persisted texts slightly ahead."""
+def read_all(sink, digests, *, event_bytes=False):
+    """Read and authenticate each row in order.
+
+    Only the strict event reader can opt into the original bytes. SQLite rows
+    are still verified as UTF-8 before delivery. A dispatcher miss, single
+    lookup or pending batch keeps the original text path.
+    """
     digests = tuple(digests)
     if len(digests) < 2 or sink.pending:
@@ -40,7 +45,9 @@ def read_all(sink, digests):
             yield read(sink, digest)
         return
-    with contextlib.closing(sink.store.iter_utf8_bytes(digests)) as stream:
+    stream = (sink.store.iter_utf8_bytes(digests, one_ahead=True)
+              if event_bytes else sink.store.iter_utf8_bytes(digests))
+    with contextlib.closing(stream):
         for _, raw in stream:
-            text = raw.decode()
+            text = raw if event_bytes and _hinted_event_model(raw) else raw.decode()
             del raw  # these texts can exceed 100 MB, keep one form of it
             yield text
@@ -266,6 +273,19 @@ def _hinted_event_model(text):
 def decode_event(text, select_model):
     """Use canonical member order as a parser hint only, never as schema evidence."""
+    from pydantic import ValidationError
+
     model = _hinted_event_model(text) or select_model(json.loads(text))
-    event = model.model_validate_json(text)
+    try:
+        event = model.model_validate_json(text)
+    except ValidationError as exc:
+        # A syntax error exposes the whole input, unlike a field error.
+        # Keep the original JSON-serializable diagnostic without validating
+        # twice or constructing text on successful reads.
+        if isinstance(text, bytes) and exc.error_count() == 1:
+            detail, = exc.errors(include_input=False, include_url=False)
+            if detail["type"] == "json_invalid" and not detail["loc"]:
+                detail["input"] = text.decode()
+                raise ValidationError.from_exception_data(exc.title, [detail], input_type="json") from None
+        raise
     if "schema_version" not in event.model_fields_set:
         raise G2IntegrityError("Closed event lacks an explicit schema version")
@@ -601,5 +621,5 @@ def _validated_event(rt, digest, wanted):


-def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
+def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only, verify_names):
     """``(digest, text, whole)`` of the events to decode, in history order.

@@ -620,5 +640,8 @@ def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
         digest for digest in elements if facts.wanted_in_event(rt, select_model, digest, wanted) is None))
     queued = set(unknown)
-    with contextlib.closing(read_all(rt.sink, unknown)) as ahead:
+    # Pydantic accepts the authenticated bytes directly. Keep text for
+    # alternate selectors and the independent match-name check.
+    binary = select_model is _event_model and not verify_names
+    with contextlib.closing(read_all(rt.sink, unknown, event_bytes=binary)) as ahead:
         texts = zip(unknown, ahead)

@@ -648,5 +671,5 @@ def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):


-def _group_texts(rt, groups, select_model, facts, *, named_only=False):
+def _group_texts(rt, groups, select_model, facts, *, named_only, verify_names):
     """The texts to decode per group, without events that were already strictly validated.

@@ -671,5 +694,5 @@ def _group_texts(rt, groups, select_model, facts, *, named_only=False):
             if facts is not None:
                 with contextlib.closing(_fact_texts(rt, elements, remaining, select_model, facts,
-                                                    named_only=named_only)) as texts:
+                                                    named_only=named_only, verify_names=verify_names)) as texts:
                     yield remaining, texts
                 continue
@@ -776,5 +799,5 @@ def grouped_matches(rt, match_ids, select_model, *, named_only=False):
         groups = {key: remaining for key, remaining in groups.items() if remaining}
     with contextlib.closing(_group_texts(rt, groups, select_model, facts,
-                                         named_only=named_only)) as readings:
+                                         named_only=named_only, verify_names=direct == "verify")) as readings:
         for remaining, texts in readings:
             collect(remaining, texts)
diff --git a/src/beta_engine/experiment_gen2/l5store.py b/src/beta_engine/experiment_gen2/l5store.py
index d321864e8d762c8a596286cd9b93e0fcabe1b34d..aaa5d01ec073ae77e6a608c1561de1f2ff972558 100644
--- a/src/beta_engine/experiment_gen2/l5store.py
+++ b/src/beta_engine/experiment_gen2/l5store.py
@@ -347,5 +347,5 @@ class L5Store:
         return raw

-    def iter_utf8_bytes(self, digests):
+    def iter_utf8_bytes(self, digests, *, one_ahead=False):
         """``get_utf8_bytes`` of every digest in order, reading slightly ahead.

@@ -359,8 +359,12 @@ class L5Store:
         source = iter(digests)
         waiting = deque()
-        with ThreadPoolExecutor(max_workers=READ_AHEAD, thread_name_prefix="g2-l5-read") as pool:
+        # Large strict models keep the caller busy. Overlap one future body
+        # with validation, leaving the ordinary queue for other readers.
+        depth = min(READ_AHEAD, 2) if one_ahead else READ_AHEAD
+        workers = 1 if one_ahead else READ_AHEAD
+        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="g2-l5-read") as pool:
             try:
                 while True:
-                    while len(waiting) < READ_AHEAD:
+                    while len(waiting) < depth:
                         try:
                             digest = next(source, _END)
```

## E · Původní vlákna s frontou dvou položek

Lokální revize `effa90e1870fadd2229bc0fed8a03a2a032d479f`.

<!-- trial:E -->
```diff
diff --git a/src/beta_engine/experiment_gen2/history_lookup.py b/src/beta_engine/experiment_gen2/history_lookup.py
index 8a64dbb5683d792239101a92390feb9cac93a453..a955712c234ab94feb3c2f11fd8f3e43f46cf865 100644
--- a/src/beta_engine/experiment_gen2/history_lookup.py
+++ b/src/beta_engine/experiment_gen2/history_lookup.py
@@ -33,5 +33,5 @@ def read(sink, digest):


-def read_all(sink, digests):
+def read_all(sink, digests, *, one_ahead=False):
     """``read`` of every digest in order, authenticating persisted texts slightly ahead."""
     digests = tuple(digests)
@@ -40,5 +40,7 @@ def read_all(sink, digests):
             yield read(sink, digest)
         return
-    with contextlib.closing(sink.store.iter_utf8_bytes(digests)) as stream:
+    stream = (sink.store.iter_utf8_bytes(digests, one_ahead=True)
+              if one_ahead else sink.store.iter_utf8_bytes(digests))
+    with contextlib.closing(stream):
         for _, raw in stream:
             text = raw.decode()
@@ -620,5 +622,5 @@ def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
         digest for digest in elements if facts.wanted_in_event(rt, select_model, digest, wanted) is None))
     queued = set(unknown)
-    with contextlib.closing(read_all(rt.sink, unknown)) as ahead:
+    with contextlib.closing(read_all(rt.sink, unknown, one_ahead=True)) as ahead:
         texts = zip(unknown, ahead)

diff --git a/src/beta_engine/experiment_gen2/l5store.py b/src/beta_engine/experiment_gen2/l5store.py
index d321864e8d762c8a596286cd9b93e0fcabe1b34d..57798440f3a78ea9e44ee7354b54f49ffa1ac969 100644
--- a/src/beta_engine/experiment_gen2/l5store.py
+++ b/src/beta_engine/experiment_gen2/l5store.py
@@ -347,5 +347,5 @@ class L5Store:
         return raw

-    def iter_utf8_bytes(self, digests):
+    def iter_utf8_bytes(self, digests, *, one_ahead=False):
         """``get_utf8_bytes`` of every digest in order, reading slightly ahead.

@@ -359,8 +359,11 @@ class L5Store:
         source = iter(digests)
         waiting = deque()
+        # Large strict models keep the caller busy. Overlap one future body
+        # with validation, leaving the ordinary queue for other readers.
+        depth = min(READ_AHEAD, 2) if one_ahead else READ_AHEAD
         with ThreadPoolExecutor(max_workers=READ_AHEAD, thread_name_prefix="g2-l5-read") as pool:
             try:
                 while True:
-                    while len(waiting) < READ_AHEAD:
+                    while len(waiting) < depth:
                         try:
                             digest = next(source, _END)
```

## F · Rozdělení pole velkého slotu s úplným ověřením výsledků

Lokální revize `a0611aa6ea11d50c99f4599ff9ed06dd3da80bee`.

<!-- trial:F -->
```diff
diff --git a/src/beta_engine/experiment_gen2/history_lookup.py b/src/beta_engine/experiment_gen2/history_lookup.py
index 8a64dbb5683d792239101a92390feb9cac93a453..1f56dde3bcc12aef3456b9e5999cd681415059e2 100644
--- a/src/beta_engine/experiment_gen2/history_lookup.py
+++ b/src/beta_engine/experiment_gen2/history_lookup.py
@@ -8,5 +8,5 @@ import json
 import os
 from contextlib import contextmanager
-from itertools import islice
+from itertools import islice, pairwise

 from beta_engine.experiment_gen2.archive_facts import archive_facts
@@ -547,4 +547,76 @@ def _names(text, match_ids):

 _ACCEPTED, _MATCH_START, _ACCEPTED_END = '{"accepted":[', '{"audit_reason":', '],"authorities":['
+_LARGE_SLOT_MIN = 32 * 1024 * 1024
+
+
+def _slot_parts(text):
+    """Partition only a canonical accepted array. Each cut must itself validate as JSON."""
+    if not text.startswith(_ACCEPTED + _MATCH_START):
+        return None
+    end = text.find(_ACCEPTED_END)
+    if (end < 0 or text.find(_ACCEPTED_END, end + 1) >= 0
+            or text.find('"accepted"', end) >= 0 or text.find("\\u", end) >= 0):
+        return None
+    # Keep every character except the commas between the parts. An apparent
+    # boundary within a record cannot produce two arrays of complete models.
+    start = len(_ACCEPTED)
+    cuts = [start]
+    for i in range(1, 4):
+        pos = text.find("}," + _MATCH_START, start + i * (end - start) // 4, end)
+        if pos < 0:
+            break
+        if pos + 2 > cuts[-1]:
+            cuts.append(pos + 2)
+    if len(cuts) < 2:
+        return None
+    cuts.append(end + 1)
+    return cuts, end
+
+
+def _large_slot(text, select_model):
+    """Bound the JSON parser's temporary storage without dropping a single result."""
+    from pydantic import TypeAdapter
+
+    from beta_engine.domain.players.calendar_continuation_match import (
+        CalendarContinuationMatch,
+        _result_observer,
+    )
+    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
+    from beta_engine.experiment_gen2.runtime_l5 import _event_model
+
+    field = GlobalSlot.model_fields["accepted"]
+    if (select_model is not _event_model or _result_observer.get() is not None
+            or field.annotation != tuple[CalendarContinuationMatch, ...] or field.metadata):
+        return None
+    parts = _slot_parts(text)
+    if parts is None:
+        return None
+    cuts, end = parts
+    try:
+        with _own_memos():
+            slot = decode_event(_ACCEPTED + text[end:], select_model)
+            if type(slot) is not GlobalSlot or slot.accepted:
+                return None
+            # A single nested array retains the two original container levels
+            # and forbids injected object members or additional arrays.
+            decoder = TypeAdapter(tuple[tuple[CalendarContinuationMatch, ...]])
+            played = []
+            for start, stop in pairwise(cuts):
+                matches, = decoder.validate_json("[[" + text[start:stop - 1] + "]]", strict=True)
+                played.extend(matches)
+            return slot.model_copy(update={"accepted": tuple(played)}).canonical_evidence()
+    except ValueError:
+        # On uncertainty the caller uses the original decoder and error location.
+        return None
+
+
+def _grouped_accepted(rt, text, select_model, facts, whole, direct):
+    if (whole and facts is not None and not facts.verify and direct not in ("1", "verify")
+            and type(text) is str and len(text) >= _LARGE_SLOT_MIN
+            and rt.store.load_readers is None):
+        slot = _large_slot(text, select_model)
+        if slot is not None:
+            return owned(rt, slot).accepted
+    return _accepted(rt, text, select_model)


@@ -757,5 +829,5 @@ def grouped_matches(rt, match_ids, select_model, *, named_only=False):
             # before resuming automatic cyclic collection.
             with paused_cyclic_gc():
-                accepted = _accepted(rt, text, select_model)
+                accepted = _grouped_accepted(rt, text, select_model, facts, whole, direct)
                 if facts is not None and whole:
                     facts.learn_event(rt, select_model, digest, (record.match_id for record in accepted))
```
