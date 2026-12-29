# Gen II · nezávislá kontrola čtení zápasů pro Finals · 29. 12. 2026

**Interní experiment.** Porovnávám `a67574fa6` s lokálním `7e36d34fb`. Poslední varianta předává `ClosedResultObserver` pouze do jedné validace JSON uzavřeného `GlobalSlot`. Při skupinovém čtení sdílí stejné množiny názvů polí jen ve výsledcích, které volající nepožaduje. Dřívější pozorovatel slotu má přednost. Zdroje [validátoru](../../src/beta_engine/domain/players/calendar_continuation_match.py) a [čtení historie](../../src/beta_engine/experiment_gen2/history_lookup.py) mají SHA-256 začínající `6d1e42a107f3` a `4e40d2f86473`.

## Běžná čtení uložené historie

- [Malá kariéra](../../tests/tools/test_compare_gen2_saved.py) využívá syntetický kalendář W52, skutečně odehrané zápasy a úložiště L5. Použil jsem seed 802, 72 hráčů, 40 revizí, `rev-000039` a kořen `963fa54eb82e808b568d1ce05a0c30ff181d9b6b03b45b4364cd574047dd6b6a`.
- Z každého uzavřeného segmentu `cp.events` jsem v pořadí klíčů vzal ID s předponou `match:`. Ze spojeného seznamu jsem četl střídavě dvě skupiny `ids[::2]` a `ids[1::2]` přes `L5Runtime.grouped_match_details`. Obě verze vrátily shodných 14 a 13 výsledků v zadaném pořadí. Obsahují 1 087 rally, 2 147 záznamů času a 2 147 změn výdrže. Každý z 95 523 modelů pod `result` měl ve své vrácené skupině vlastní množinu. Souhrnný otisk obou podob JSON podle postupu níže je `1d35dbdbd459739f850a599d588d217ffe5c3d1e50cbe43ab63fb5b228b91a88`.
- Úplný `l5audit.replay_audit` s jediným pracovníkem a přepínači `SQUASH_GEN2_REPLAY_READ_REUSE` a `SQUASH_GEN2_SHARED_FIELD_SETS` v režimu `verify` zopakoval všech 39 příkazů bez kotvy. Obě skupinová čtení nalezla výsledky v aktivním okně. Archivní větev Replay jsem proto ověřil zvlášť přepnutím `rt._replay` nad reálnou historií v režimech `verify` a `0`. První kontroluje shodu s jednotlivým čtením, druhý volá jednotlivá čtení přímo.

## Jeden skutečný uzavřený slot FAX

První uložený úsek [laboratoře](GEN2_DEEP_LAB_20261229.md) do S1 W05 má 276 zápasů. Z jeho `rev-000104` jsem samostatně dekódoval uzavřenou událost s indexem 63 a ponechal první a poslední zápas. Všech 32 výsledků události včetně 1 594 rally, 3 156 záznamů času a 3 156 změn výdrže dalo ve všech režimech shodný souhrnný otisk `46937818c4129d71f653f870d6edba36038c3bf315b9f2e6405c330ef9e594ab`. Oba ponechané výsledky mají dohromady 8 445 samostatných množin názvů bez průniku s dalšími výsledky.

| Verze a `SQUASH_GEN2_SHARED_FIELD_SETS` | Různé množiny ve zbývajících 30 výsledcích | Peak RSS procesu v KiB |
|---|---:|---:|
| Základ, `1` | 130 170 | 390 132 |
| Kandidát, `0` | 130 170 | 390 488 |
| Kandidát, `1` | 38 | 326 324 |
| Kandidát, `verify` | 38 | 326 404 |

Každý řádek odpovídá jednomu spuštění níže uvedené sondy v samostatném procesu na CPU 0. Použil jsem CPython 3.12.14, Pydantic 2.14.2 a všude stejný ověřený nativní modul základny `0600a9d4…`. Maximum zahrnuje načtení, kontrolu i vytvoření otisků. Z těchto hodnot nelze vyvozovat rychlost celého otevření, Replay ani W61.

Spusťte z laboratorního checkoutu s exporty a uzavřenou kopií `$D/65/fax.sqlite` podle [postupu přípravy](GEN2_DEEP_LAB_20261229.md). Pro základ nastavte `TREE` na cestu ke zdrojovému checkoutu `a67574fa6`, pro kandidáta na `.`. Zvolte `MODE` podle tabulky. Při přenosu modulu do nového prázdného checkoutu kopírujte i jeho záznam `_g2_canonical.build.json` a spusťte `python -I tools/build_gen2_canonical.py --check`.

```bash
PYTHONPATH="$TREE/src:." SQUASH_GEN2_SHARED_FIELD_SETS="$MODE" MALLOC_ARENA_MAX=2 \
  taskset -c 0 nice -n 10 python - "$D/65/fax.sqlite" <<'PY'
from hashlib import sha256
import json, resource, sys
from pathlib import Path
from types import SimpleNamespace
from beta_engine.experiment_gen2 import history_lookup as h, l5store, runtime_l5 as r
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.shared_field_sets import _models
from tools.compare_gen2_saved import _snapshot

configure_internal_runtime()
keep = {"FAX-V03-B01:qualification:Q1:R1-N1", "FAX-V03-S01:qualification:Q6:R1-N2"}
with _snapshot(Path(sys.argv[1]).resolve()) as (store, _):
    [(branch,)] = store.db.execute("SELECT branch_id FROM l5_branches")
    head, root = store.branch_head(store.run_id, branch)
    header = store.read_header(store.run_id, head, root)
    data = store.get_json(header["summary"])["closed"]["cp.events"]
    event = l5store.ClosedSeq("cp.events", **data).element_digests(store)[63]
    assert event == "518652fdbbe2f86f7e2d37cc0cf2393560c5484423ed2e10c17fa3b008b4d3b7"
    raw = store.get_utf8_bytes(event)
    rt = SimpleNamespace(run_id=store.run_id, branch_id=branch)
    args = (rt, raw.decode(), r._event_model)
    matches = h._group_accepted(*args, keep) if hasattr(h, "_group_accepted") else h._accepted(*args)
    own, rest, bodies = [], set(), []
    for m in matches:
        names = [id(x.model_fields_set) for x in _models(m.result)]
        if m.match_id in keep:
            own.extend(names)
        else:
            rest.update(names)
        full = m.model_dump_json().encode()
        unset = m.model_dump_json(exclude_unset=True).encode()
        bodies.append(dict(data=sha256(full).hexdigest(), unset=sha256(unset).hexdigest(), size=len(full)))
    assert len(matches) == 32 and len(own) == len(set(own)) == 8445 and set(own).isdisjoint(rest)
    print(head, root, len(rest), sha256(json.dumps(bodies, sort_keys=True).encode()).hexdigest())
    print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
PY
```

## Záměrně vnořené čtení a chyby

Při běžném čtení výše uvedených historií jsem vnořený dotaz nezaznamenal. V testu jsem do `FieldSets.share` při čtení prvního zápasu malé kariéry vložil další požadavek na druhý zápas stejného slotu.

- V devíti cestách s režimy `1` a `verify` dostalo každé vnořené čtení 5 695 nezávislých množin pro 5 695 modelů výsledku. Zahrnul jsem skupinové čtení, vypnuté sdílení, otevřenou transakci, obě cesty Replay, obalený výběr modelu, individuální čtení, dávku a dávku s `named_only`. Bez této injekce se s původním pozorovatelem i bez něj u všech devíti cest shodoval výsledek i počet volání pozorovatele se základem.
- Vnořený Pydantic validátor, zkopírovaný kontext vlákna, vstup Python, jiný typ kontextu, `ClosedSlotRoster` a `KnownSlotRoster` zachovaly izolaci. Chybná identita a prázdné rally zastavily předání vadného výsledku pozorovateli. Ze 21 obměn textu slotu obě verze přijaly stejné čtyři a shodně odmítly 17 včetně cizího vlastníka, chyb logů, verze a neúplného JSON.
- Čtení se zastavilo při vyvolané výjimce `MemoryError`, při chybě vlastníka `LookupError` i při změně sdílené množiny. Změna vyvolala `G2IntegrityError`. Po opuštění obsluhy výjimky nezůstala podle slabých odkazů živá tabulka ani odložený výsledek, i při vypnutém cyklickém GC. Po odstranění závady se čtení shodovalo s původním. Bez nativního modulu režim `1` četl bez sdílení a `verify` selhal výslovně.

**Odmítnuté varianty.** Dvě lokální zkoušky s dočasným `ContextVar` zasáhly také výsledek vnořeného volajícího. U něj zůstalo jen 36 množin pro 5 695 modelů. Druhá úprava izolovala skupinový dotaz, mezera přetrvala u veřejného čtení. Žádné takové dočasné nastavení v hodnocené variantě nezůstalo. První verze explicitního kontextu navíc posílala `observer=None` i původním dvouargumentovým dekodérům. Selhalo 35 případů [kontroly příslušnosti](../../tests/experiment_gen2/test_match_membership.py). Oprava zachovala původní volání mimo sledovaný průchod.

## Cílené testy a omezení

V čistém prostředí po sestavení nativního modulu prošlo 171 kontrol z prvního příkazu. Druhý příkaz spouští [samostatný regresní test](../../tests/experiment_gen2/test_gen2_compact_history_runtime.py) se skutečně odehraným slotem, vnořeným čtením a injekcí chyby.

```bash
PYTHONPATH=src:. taskset -c 0 python -m pytest -q -o addopts= --tb=short \
  tests/experiment_gen2/test_{match_membership,archive_facts,finals_direct_events,grouped_finals_match_history,gen2_shared_field_sets,gen2_compact_history}.py
PYTHONPATH=src:. taskset -c 0 python -m pytest -q \
  tests/experiment_gen2/test_gen2_compact_history_runtime.py::test_archived_match_read_keeps_full_logs_and_does_not_share_returned_models
```

**Samostatné riziko v původním načítání.** Při dodatečné kontrole s `SQUASH_GEN2_SHARED_FIELD_SETS=verify` prošlo 19 z 20 případů. V [testu čteček](../../tests/experiment_gen2/test_load_readers.py) `test_the_load_decodes_only_wanted_events_and_nobody_the_ones_after_them` obsloužilo pomocné vlákno 58 úloh při limitu 56. Izolovaný pytest prošel na obou verzích. Při 24 opakováních stejné testovací funkce s nově vytvořenými vstupy překročil základ limit jednou, kandidát dvakrát. Čísla neurčují četnost v provozu. Výběr lze zopakovat tímto příkazem.

```bash
PYTHONPATH=src:. SQUASH_GEN2_SHARED_FIELD_SETS=verify taskset -c 0 python -m pytest -q \
  tests/experiment_gen2/test_{gen2_finals_ahead,load_readers,archive_workers}.py \
  -k 'admission or the_load_decodes or known_event or archive_workers and (serial or the_parent or reader_threads or only_a_tuple or off_by_default)'
```

[`_LoadReaders`](../../src/beta_engine/experiment_gen2/load_readers.py) nejprve zadá celou frontu a potom připojí funkce pro rušení zbývající práce. Když jsem první `Future.add_done_callback` úmyslně zdržel do dokončení poslední úlohy, proběhlo všech 60 na obou verzích. Test používá zástupné záznamy, kde se nové sdílení vůbec nezapíná. Doporučuji samostatně prověřit včasné zastavení přednačítání a ponechat původní limit v testu. Výsledky nepředstavují schválení integrace.
