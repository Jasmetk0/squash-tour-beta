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
