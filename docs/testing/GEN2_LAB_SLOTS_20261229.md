# Proč jsou staré zápasy při startu W61 tak drahé

Výchozí [profil spuštění](../../tools/gen2_perf_lab/results/20261229/recovery/w61-profile.json) ukázal, že Admin při prvním otevření ověřuje i účastníky Finals. Čtyři vyžádané výsledky leží v různých částech dřívějšího archivu. Běžné skupinové čtení kvůli nim ověřilo 83 událostí s 1 470 výsledky a 1 455 636 756 bajty textu. Stejná cesta je zatížena už při přijetí účastníků ve W55.

V samostatném běhu jsem zapnul Memray 1.21.0 pouze po dobu `grouped_matches`. Použil jsem agregované alokace, vypnuté nativní zásobníky a vypnuté trasování individuálních alokací Pythonu. V okamžiku maxima 716 133 661 sledovaných živých bajtů připadalo 531 151 622 na `model_validate_json`, dalších 73 134 687 na aktuální text a 49 940 409 na rozbalená těla ve frontě. Tato čísla popisují současně živé alokace uvnitř čtení, nikoli celý proces. Čísla RSS níže měří celý proces. Čas startu zahrnuje otevření Adminu, zatímco jeho nejvyšší RSS zahrnuje i první dotaz po otevření.

## Přednačítání a převod UTF-8

Všechny zdejší varianty čtou původní řádky, ověřují obálku i otisk a validují celé výsledky. Porovnání vyžaduje stejnou hlavu, důkazy linie, žebříček, obsah dotazu, výběr zapisovače i počty úkonů úložiště. Kromě výslovně označené první sondy běží každý proces samostatně na CPU 0 a 4 ve stejném prostředí `fast` bez pomocných procesů. Jde o první otevření procesu bez požadavku na studenou souborovou cache.

[Vstupy, otisky kódu a všechna pozorování](../../tools/gen2_perf_lab/results/20261229/recovery/ablation.json) a [reprodukční příloha](GEN2_LAB_REPRO_20261229.md). V šestnácti procesech po sobě šly bloky `ABDC`, `BCAD`, `CDBA`, `DACB`. Každá verze se vyskytla právě jednou na každé pozici a každá uspořádaná dvojice různých verzí se uvnitř bloků objevila právě jednou vedle sebe. Tabulka používá mediány vždy čtyř běhů.

| Čtení | Wall s | CPU s | Nejvyšší RSS MiB | Změna RSS vůči A |
|---|---:|---:|---:|---:|
| A · tři vlákna, předání textu | 68,35 | 71,81 | 1 259,4 | — |
| B · jedno vlákno, fronta dvou položek | 69,77 | 72,93 | 1 164,0 | −7,6 % |
| C · validace přímo z úspěšně ověřených bajtů | 66,17 | 69,58 | 1 232,6 | −2,1 % |
| D · obě úpravy | 67,75 | 71,07 | 1 088,6 | −13,6 % |

**Proč zůstávají mimo kandidáta.** B má delší čas ve všech blocích. C přineslo malý pokles špičky a jeden z bloků byl o 8,0 % pomalejší. V případě chyby je navíc potřeba přesně zachovat původní textové vstupy v diagnostice. D zpočátku vyšlo o 10,4 % rychleji v sondě se souběžnou prací. V samostatné sérii A B B A B A A B stejné srovnání už dalo 66,93 → 70,37 s (+5,1 %), 70,19 → 73,59 s CPU (+4,9 %) a 1 256,1 → 1 092,0 MiB (−13,1 %). Všechna čtyři spuštění byla pomalejší. Ve vyvážené čtveřici je rozdíl jen −0,9 % času. Zisk v paměti je opakovatelný, časový výsledek závisí na podmínkách.

### Co udělá samotná kratší fronta

Varianta E mění pouze maximální počet připravených těl ze tří na dvě při stejném limitu vláken jako A. Při prvním pořadí vyšla všechna čtyři otevření rychleji. Proto jsme pořadí v následující sérii obrátili. Záporné hodnoty znamenají pokles proti A.

| Pořadí | Wall A → E s | CPU A → E s | RSS A → E MiB | Změna wall | Rychlejší otevření |
|---|---:|---:|---:|---:|---:|
| A E E A E A A E | 74,739 → 70,700 | 78,271 → 74,011 | 1 253,6 → 1 250,3 | −5,4 % | 4/4 |
| E A A E A E E A | 74,403 → 74,925 | 77,985 → 78,311 | 1 260,4 → 1 256,2 | +0,7 % | 2/4 |

V JSON je pořadí pozic vždy `ABBABAAB`. U `queue` označuje první rameno kontrolu, u `queue_reversed` variantu E. Otisky obou zdrojů jsou tedy v opačném pořadí. Při opakování se CPU změnilo o +0,4 % a RSS o −0,3 %. Během čtvrtého procesu opakování proběhla i krátká kontrola účetních součtů pro jiný report. Další benchmark souběžně neběžel. Viditelný zisk z prvního pořadí se nepotvrdil. E ponecháváme pouze k reprodukci.

## Rozdělení práce parseru uvnitř jedné události

Největší slot má 73 134 646 B, 96 zápasů a 4 716 rally. Jde o slot 3 na pořadové pozici týdne 107, v manifestu událost 369 ze 425. Varianta F ověřuje celé pole `accepted` až ve čtyřech částech. Členy jsou stále skutečné `CalendarContinuationMatch` s úplným `MatchResult`. Parser ověřuje i zápasy, které dotaz nepotřebuje. Po validaci všech položek se znovu uplatní pravidla pro celou událost včetně pořadí, jedinečnosti, vlastníka, otisku snímku, losu a vazeb mezi částmi. Při nejistotě čte celou událost původní parser.

Všechny časy pocházejí z oddělených průchodů. Pro samotný slot měříme od dostupného textu do návratu validovaného objektu. Za tímto intervalem se ověří ještě přesná shoda nově kódovaných bajtů. U každé varianty jde o čtyři opakování, opět v pořadí A B B A B A A B. Výstupy si zachovávají všechny znaky a při 96 zápasech i po 9 336 položkách časové osy a výdrže.

| Největší slot | Původní | Po částech | Změna | Nižší hodnota |
|---|---:|---:|---:|---:|
| Vrchol RSS po validaci | 795,1 MiB | 662,8 MiB | −16,6 % | 4/4 |
| Vrchol RSS po navazující kontrole bajtů | 941,7 MiB | 802,3 MiB | −14,8 % | 4/4 |
| Wall | 2,558 s | 2,432 s | −4,9 % | 2/4 |
| CPU | 2,534 s | 2,413 s | −4,8 % | 2/4 |

Všech 425 událostí W61 prošlo kontrolou velikosti. Obě cesty se porovnaly u všech 33 slotů od 32 Mi znaků, kterých se tato změna mohla týkat. Celkem šlo o 1 516 502 142 B, 1 810 výsledků, 96 731 rally, 191 652 položek časové osy a 191 652 změn výdrže. Shoda pokrývá kanonické bajty každé původní události, úplný model včetně výchozích hodnot, výstup s `exclude_unset=True`, jména výslovně dodaných polí i pořadí zápasů.

Samostatný kontrolní skript porovnal 35 případů včetně největšího slotu. Pro změny a poškození používá prvních 12 jeho zápasů a doplní za kořen JSON mezery do přesné velikosti pro daný pokus. Sleduje stejný výsledek nebo stejný druh chyby, kód, umístění a text diagnostiky bez vlastního vstupního těla. Zahrnuje opakované či escapované klíče, falešné hranice, narušenou identitu požadavku, jiný snímek, chybějící logy, pořadí, duplicitu přes hranici částí a volání pozorovatele. Všech 35 případů se shodlo.

## Co dělení změnilo při skutečném otevření

Dvanáct z 83 kontrolovaných událostí překročilo práh pro dělení. Šlo o 648 989 468 znaků a 788 zápasů. V samostatném měření alokací se stejným rozsahem jako v úvodu kleslo maximum sledovaných živých bajtů ze 716 133 661 na 586 334 135 (−18,1 %). Na vrcholu jich 392 843 234 připadalo na `TypeAdapter.validate_json`, dalších 17 574 836 na aktuální část. Původní text i dvě rozbalená těla ve frontě dál zabíraly stejné místo. Profilovací běhy se částečně překrývaly s jinou diagnostikou, jejich čas do porovnání nevstupuje.

Osm izolovaných spuštění bez profileru dalo tyto mediány. Zde i níže F označuje čtení po částech, ve dvouramenných souborech JSON je to druhé rameno B.

| Admin W61 | Původní | F | Změna | Nižší hodnota |
|---|---:|---:|---:|---:|
| Nejvyšší RSS celého procesu | 1 256,1 MiB | 1 121,7 MiB | −10,7 % | 4/4 |
| První otevření, wall | 70,504 s | 68,389 s | −3,0 % | 1/4 |
| První otevření, CPU | 74,061 s | 71,761 s | −3,1 % | 1/4 |
| Navazující dotaz, wall | 1,080 s | 1,179 s | +9,2 % | 1/4 |

Rozdíl mediánů otevření může mást. Změny mezi sousedními páry jsou +1,3 %, +1,8 %, −9,2 % a +5,0 %. Ani rychlejší medián, ani pomalejší navazující dotaz nejsou důkazem příčiny.

### Proč přísné párování odmítlo výsledky

První pokus s Memray se zastavil na neshodě čítačů. Také nástroj `pairs` tyto výsledky odmítá, což jsme ověřili i po změření všech osmi procesů. Podmínky párování zůstaly beze změny. Pro nový rozbor jsme zvlášť ověřili identitu obou větví a požadovali přesnou shodu čítačů uvnitř každé z nich. Ve všech čtyřech případech F se změnily právě tři čítače zapisovače při otevření. Poté jsme zopakovali Memray s těmito očekávanými hodnotami a zvlášť trasovali původ každého volání zapisovače při zpracování 12 velkých událostí.

| Původ dodatečného kódování ve F | Počet | Bajty |
|---|---:|---:|
| `match_seed` kontrolovaný z `GlobalSlot.canonical_evidence` | 788 | 112 962 |
| `plan_knockout_run_matches` | 23 | 896 586 |
| Otisk plánu | 23 | 39 281 |
| `TournamentDrawAuthority` pro topologii | 23 | 1 170 728 |
| `TournamentDrawAuthority` pro plán | 23 | 1 170 728 |
| **Součet** | **880** | **3 390 285** |

Čítač `calls` již zahrnuje 46 položek z `models`. Uloženy jsou i rozdíly před sjednocením koncového rámce vstupu do Pydanticu. Součet výše vysvětluje veškerou změnu na úrovni skupinového čtení i celého otevření. Varianta nejprve ověřuje obálku bez výsledků a nakonec celou sestavenou událost. Při druhém průchodu opakuje práci s plánem a seedy. Obě větve přečetly 3 575 těl a 2 738 516 684 B, shodly se také hlavy, žebříčky, důkazy linie, posloupnost identit zápasů i výstup dotazu.

**Rozhodnutí o F.** Ponechat jen v příloze. Pro další pokus má cenu hledat způsob, jak v jedné validaci zpracovat všechny výsledky s menší špičkou bez dvojí kontroly plánu. Nutná je i zkouška chybové cesty na celém slotu.

## Co stojí odmítnutí poškozeného slotu

Pro čtyři selhání jsem zopakoval i celý vstup se všemi 96 zápasy bez výplně. V 16 nových procesech se nejdřív načetlo a ověřilo původní tělo. Až v paměti se změnil jeden znak nebo pořadí výsledků. Změny nikdy neprošly do uložené historie. Měří se pouze doba potřebná k odmítnutí na úrovni dekodéru. Vždy A B B A, medián dvou průchodů na variantu.

| Zásah do textu | Wall původní s | Wall F s | Změna wall | Změna CPU |
|---|---:|---:|---:|---:|
| Jiný `request_fingerprint` posledního výsledku | 2,763 | 4,606 | +66,7 % | +66,7 % |
| Přesun prvního výsledku na konec pole | 4,068 | 6,627 | +62,9 % | +63,5 % |
| Jiný `source_checkpoint_fingerprint` | 3,676 | 5,537 | +50,6 % | +50,4 % |
| Chybí poslední znak JSON | 0,388 | 0,441 | +13,7 % | +13,6 % |

Každý vstup skončil očekávanou chybou `GlobalSlot`. Shodoval se počet chyb i otisk výstupu `ValidationError.errors(include_url=False, include_context=False, include_input=False)`. Mediány špiček RSS se lišily nejvýš o 0,09 %. Varianta F při neúspěchu použije původní parser kvůli diagnostice. Na některých poškozeních tak platí náklady obou cest.

## Reprodukce

[Všechna měření F](../../tools/gen2_perf_lab/results/20261229/recovery/large-slots.json) zaznamenávají i odmítnutí přísným párováním, rozdíly čítačů, zdroj alokací, otisky poškozených vstupů a jednotlivá pozorování. Pracujte na soukromé kopii přesně té W61, která je popsaná v [referenci](GEN2_DEEP_LAB_20261229.md). V [příloze](GEN2_LAB_REPRO_20261229.md) vyberte jednu změnu, pro poslední měření `T=F`. Vytvořte si i kontrolu ze stejného stromu. Z kořene laboratoře nastavte `DB` na absolutní cestu k uzavřené databázi.

```bash
git worktree add --quiet --detach "$R/base" b5119e4afeb992cdc834b8361ee458e3f17c4d6b
cp "$LAB"/src/beta_engine/experiment_gen2/_g2_canonical.* "$R/base/src/beta_engine/experiment_gen2/"
export BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_MAX_READERS=1
export SQUASH_GEN2_MATCH_WORKERS=0 SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_SLOT_WORKERS=1
i=0
for arm in A B B A B A A B
do
  i=$((i + 1))
  tree="$R/base"
  if test "$arm" = B; then tree="$R/test"; fi
  PYTHONPATH="$tree/src:$LAB" taskset -c 0,4 python -m tools.bench_gen2_recovery "$DB" --open-only >"$R/open-$i.json"
done
```

Druhá větev v tomto příkazu vždy znamená vybranou variantu. Pro B až E lze použít `python -m tools.gen2_perf_lab.pairs "$R"/open-*.json`. U F tento příkaz správně skončí odmítnutím kvůli odlišným počtům kódování. Před vyhodnocením jednotlivých časů F jsme porovnali kompletní `identity`, `writer_context`, všechny čítače `inspect` a veškeré čítače `fresh` proti zveřejněným údajům pro příslušnou větev. Na odchylku od těchto hodnot se závěr nevztahuje.

Pro jednotlivé sloty použijte níže uvedený skript jen s variantou F. Uložte ho jako `$R/slot_repro.py`. V témže cyklu spusťte v samostatném procesu příkaz uvedený na prvním řádku, samostatně pak jednou druhý řádek pro celou kontrolu.

```bash
PYTHONPATH="$tree/src:$LAB" taskset -c 0,4 python "$R/slot_repro.py" "$DB" "$arm" >"$R/slot-$i.json"
PYTHONPATH="$R/test/src:$LAB" taskset -c 0,4 python "$R/slot_repro.py" "$DB" all >"$R/all.json"
```

<details>
<summary>Skript pro vstup z autentizované kopie W61 a porovnání 33 velkých slotů</summary>

```python
"""One body in a fresh process (A/B), or all large slots in a single offline comparison (all)."""
import gc
import hashlib
import json
import sys
import time
from contextlib import closing
from itertools import chain
from pathlib import Path

from tools import bench_fax_v03_full_season as fax
from tools.compare_gen2_saved import _snapshot
from tools.gen2_benchmark_memory import peak_rss_kib
from tools.rng_v3.fax_logs import _checkpoint_window, _Inventory

if not __debug__:
    raise RuntimeError("Enable assertions")
fax.configure_benchmark_runtime()
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.domain.tournaments.inspection_inputs import saved_load_inputs
from beta_engine.experiment_gen2 import history_lookup as h
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _event_model, active_writer, paused_cyclic_gc

target = "ec82115d9e020d4e68e397106887d6f4899304fd93ef1a6325c278fa6a16b366"


def decode(rt, text, arm, complete):
    with paused_cyclic_gc(), h._own_memos():
        w, c = time.perf_counter(), time.process_time()
        event = h.decode_event(text, _event_model) if arm == "A" else h._large_slot(text, _event_model)
        timing = [time.perf_counter() - w, time.process_time() - c, peak_rss_kib()]
        assert type(event) is GlobalSlot
        h.owned(rt, event)
        for match in event.accepted:
            h.owned(rt, match)
            assert match.sealed_bytes is None and match.result.rally_log.events
            assert match.result.timeline_log.events and match.result.stamina_log.transitions
        raw = rt._decoded_event_bytes(event)
        assert raw == text.encode()
        counts = [len(event.accepted), sum(len(m.result.rally_log.events) for m in event.accepted)]
        evidence = [hashlib.sha256(raw).hexdigest(), *counts]
        del raw
        if complete:
            for omit in (False, True):
                encoded = event.model_dump_json(exclude_unset=omit).encode()
                evidence.append(hashlib.sha256(encoded).hexdigest())
                del encoded
        return evidence, timing


def inspect(store, arm):
    [(pointer, head, root)] = store.db.execute("SELECT * FROM l5_branches")
    assert head == "rev-000628"
    store.authenticated_lineage(store.run_id, pointer, expected_head=(head, root))
    seq, part = _checkpoint_window(store, store.run_id, {"head": head, "root": root})
    ids = list(chain(seq.element_digests(store), part["window"]))
    assert len(ids) == part["count"] == 425 and target in ids
    with (
        closing(L5Runtime(store, store.run_id, pointer)) as rt,
        active_writer(rt._native_writer),
        saved_load_inputs(),
    ):
        assert rt._native_writer is not None
        gc.collect()
        if arm in ("A", "B"):
            text = store.get_blob(target)
            assert len(text.encode()) == 73134646
            proof, timing = decode(rt, text, arm, False)
            assert proof == [target, 96, 4716]
            return {"body": proof, "wall_cpu_s_peak_kib": timing, "after_proof_kib": peak_rss_kib()}
        assert arm == "all"
        inv, results = _Inventory(), []
        for digest in ids:
            text = store.get_blob(digest)
            if len(text) < 32 * 2**20 or h._slot_parts(text) is None:
                continue
            inv.add_event(text.encode())
            a = decode(rt, text, "A", True)[0]
            b = decode(rt, text, "B", True)[0]
            assert a == b and a[0] == digest
            results.append(a)
            del text
            gc.collect()
        assert len(results) == inv.events == 33 and len(inv.match_ids) == 1810
        assert inv.rallies == 96731 and inv.timeline_events == 191652
        return {"rows": results}


with _snapshot(Path(sys.argv[1]).resolve(strict=True)) as (db, source):
    db.db.execute("PRAGMA query_only=ON")
    result = inspect(db, sys.argv[2])
print(json.dumps({"source": source, **result}))
```

</details>
