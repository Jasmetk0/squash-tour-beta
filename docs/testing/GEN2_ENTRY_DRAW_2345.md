# Gen II – přihlášky a losování, #2345

Draft / HOLD. Rozhodnutí o merge zůstává Radimovi. [Anonymizované výsledky po příkazech](results/gen2_entry_draw_2345.json) zahrnují profily, plné identity vstupů a výstupů, samostatné časy kopie a otevření, ABBA a obnovu. Žádné databáze, jednotlivé přihlášky ani jména hráčů nejsou součástí PR.

## Co měření ukázalo

Soukromá data z #2344 v cloudu nebyla. Proto jsem použil řízenou kariéru s postupně delší historií a nezávisle vygenerovaný referenční začátek S1. Původních 89,3 % je podíl fází Entry a Draw na rozdílu mezi sezónami v #2344. Podíl jednotlivých funkcí na tomto rozdílu zůstává neznámý. W55 se běžných přihlášek ani losů v těchto oknech neúčastní. Finals jsem neměřil ani neupravoval.

| Vstup na začátku týdne | Saved | Hráčů / edic | Předchozí odehrané sloty | Uzavřené + aktivní doklady | Rozhodnutí + losy | Přihlášek po prvním rozhodnutí | Přečtené bajty A při prvním rozhodnutí / při jednom losu |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S0 W07, o=6 | rev-000013 | 72 / 11 | 0 | 12 + 1 | 2 + 1 | 128 | 211 146 / 770 468 |
| S0 W23, o=22 | rev-000077 | 72 / 11 | 16 | 76 + 1 | 2 + 1 | 386 | 481 572 / 1 456 168 |
| S0 W43, o=42 | rev-000157 | 72 / 11 | 36 | 156 + 1 | 2 + 1 | 716 | 831 802 / 2 347 394 |
| FAX S1 W02, o=62 | rev-000069 | 1 040 / 304 | 0 | 68 + 1 | 1 + 4 | 11 966 | 11 012 348 / 52 411 750 |

Ve třech kontrolních oknech se opakuje stejná geometrie turnaje a časování. Hráči, jejich způsobilost a stav kariéry se přirozeně vyvíjejí. Počet SQL příkazů v A zůstal 43, 33 a 63 pro obě rozhodnutí a los, počet čtených bloků 8, 0 a 22. První rozhodnutí čte předchozí doklad z archivu. Druhé má předchůdce v aktivním týdnu a čte nula bloků. I tak musí zpracovat rostoucí seznam. Při losu se objem rozbalených dat mezi o=6 a 42 ztrojnásobil. Tyto výsledky nepodporují hypotézu, že v těchto oknech přibývají dotazy na všechny minulé turnaje.

### Profil a ověření příčiny

Čísla řádků odkazují na A. Časy cProfile jsou včetně volaných funkcí a nesčítají se. JSON pro každou sledovanou funkci uvádí počet volání, vlastní čas a čas včetně potomků v sekundách. Před změnou proběhl průzkum na skutečných příkazech. Uložené profily jsou samostatná opakování s počítáním SQL.

- V S1 W02 strávil první los G01 v `native_entry_portfolio.py:919` při dohledávání původu přihlášek 2,629 s z profilovaných 4,166 s. `runtime_l5.py:2038` četl historii 12× (0,872 s). `native_entry_portfolio.py:440` počítal otisk portfolia 12× (0,612 s), protože ho znovu odvozovalo i ověření každého dokladu. Počet otisků jednotlivých běžných edic v `native_qmain.py:103` klesl z 3 610 na 610. Velikost tohoto průchodu závisí na plánovaném portfoliu, které je během kariéry stejné.
- V B získají Preview a Execute každý svůj vlastní otisk. Při shodě přesné dvojice (týden, slot) sdílí sestavení pole s kontrolou uzávěrky načtené rozhodnutí. Kód stále validuje jeho schéma, původní pozici, rozsah Run/Branch, přihlášku, pořadí a zmrazený žebříček. Kontrola souboru, vlastníků, Saved pozice a změn SQLite ohraničuje čtení. Po návratu se nic neuchovává. Čítače SQLite slouží pouze k zamítnutí změny.
- Každý ze čtyř losů FAX tak čte 24 místo 30 bloků a 42 884 218 místo 52 411 750 B (−18,2 %). Počet SELECT klesl z 60 na 52, všech SQL z 75 na 71 včetně čtyř nových kontrol verze. G01 má stále šest konverzí ověřeného slotu na dávku. Na kontrolních losech vznikly přihlášky jindy než při uzávěrce. Tam zůstalo 22 bloků a 48 SELECT, SQL vzrostlo z 63 na 67. Tento rozdíl odděluje účinek sdílení dokladu od změny výpočtu otisku.
- Při rozhodnutí FAX dominovaly preference (`native_entry_portfolio.py:670`, 2,542 s ze 7,176 s). Počet projekcí hráčů zůstal 1 892. Bez změny RNG či modelu odstraňujeme jinou opakovanou práci. `entry_portfolio.py:209` už otisk celého zmrazeného seznamu vrací a `native_entry_validation.py:163` už z každé platné přihlášky vytvořil právě jedno podání. Použití těchto výsledků snížilo počet výpočtů otisku seznamu a vytvoření ověřeného slotu ze čtyř na dva pro každý z obou úkonů. V A trvaly 0,198 a 0,458 s. Explicitní kontexty včetně prognóz zůstávají oddělené. Převod dřívějšího seznamu a rozhodnutí k úplné JSON validaci používá existující `canonical_bytes` s nativním writerem a původní záložní cestou.
- Nadále se přenáší celý seznam včetně starších přihlášek. Kopie Preview (`runtime_l2.py:859`) zabrala v A 0,905 s. Její izolace chrání připravený příkaz před změnou odpovědi. Ani tato kopie, ani formát historie, pořadí, volba hráčů, nasazení nebo bodová pravidla se nemění. Dlouhodobým limitem zůstává velikost dokladů. Další měření potřebuje shodná okna skutečných pozdějších sezón, včetně obnovy a paměti. Z těchto dat nelze potvrdit 25 nebo 50 sezón ani odhadnout jejich čas.

## Párové časy bez profileru

Každá větev běžela dvakrát, v pořadí A01, B01, B02, A02. Pro každý vstup samostatný proces s pevným CPU, čtyři nezávislé vstupy souběžně. Každá další skupina čekala na dokončení celé předchozí skupiny. Bez dalších testů a bez SQL trace. Čas okna je součet neprolínajících se volání `_exec_and_save` včetně Preview, potvrzeného Execute a skutečného Save po každém příkazu. Výběr dalšího příkazu, příprava, čtení vstupní identity, kopírování, otevření, kontrola výsledků, opětovné otevření a Restore jsou mimo čas příkazů. CPU je procesní čas v sekundách. Paměť je maximum procesního high-water mark zjištěného po příkazech, zahrnuje i otevření. Nejde o přírůstek způsobený příkazem.

| o | Entry A → B (s) | Draw A → B (s) | Celkem A → B (s) | Změna | CPU celkem A → B (s) | Peak RSS A → B (KiB) |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | 0,277 → 0,236 | 0,086 → 0,079 | 0,363 → 0,315 | −13,32 % | 0,348 → 0,305 | 137 236 → 137 368 |
| 22 | 0,323 → 0,355 | 0,118 → 0,123 | 0,441 → 0,478 | +8,25 % | 0,427 → 0,468 | 293 492 → 293 508 |
| 42 | 0,494 → 0,337 | 0,250 → 0,144 | 0,744 → 0,480 | −35,49 % | 0,729 → 0,471 | 475 848 → 474 560 |
| 62 | 4,917 → 4,932 | 12,751 → 11,393 | 17,668 → 16,325 | −7,61 % | 17,582 → 16,264 | 378 848 → 388 360 |

Časy jsou aritmetické průměry dvou úplných oken na verzi. V referenčním okně trvaly běhy postupně 17,633 / 17,053 / 15,596 / 17,703 s. Čtyři losy dohromady zrychlily o 10,65 % (CPU −10,47 %). Samotné rozhodnutí bylo o 0,29 % pomalejší (CPU +0,23 %). Žádné prokazatelné zrychlení Entry. Průměrná suma časů Save v tomto okně stoupla přibližně z 0,13 na 0,28 s a maximum RSS vzrostlo o 9 512 KiB. Perzistenční kód se neměnil. Také jednotlivé losy mohou být pomalejší, například první G01 měl v B01 4,413 s oproti 3,602 s v A01. Pouhá dvě opakování a rozptyl krátkých oken nedovolují odhad sezónní úspory. Předběžná měření při souběhu s testy byla oddělena a do výsledků nevstupují.

Pro kontrolu zhoršení v o=22 jsem samostatně zopakoval jen tento vstup v pořadí B03, A03, A04, B04. Znovu vygenerované tři kontrolní databáze měly totožné SHA-256. Na CPU 1, se souběžnými ověřovacími úlohami na jiných jádrech, byla okna 0,333 / 0,410 / 0,356 / 0,331 s (A 0,383 → B 0,332 s, −13,31 %). Směr změny tedy není stabilní. Série je v JSON pod `followup_BAAB` zvlášť.

## Kontrola totožnosti a obnovy

V každé ze čtyř částí ABBA se porovnávalo všech 14 příkazů včetně mezilehlých Saved ID a rootů, bez jediné odchylky. Kontrolní součty zachycují celý doklad včetně požadavku, pořadí všech přihlášek, schválené pole, vstup losu se seedem a účastníky, výsledný los a rozvrh slotů. Kontrola proběhla i po uzavření a fyzickém znovuotevření každé kopie. Společné identity jsou v JSON uvedeny jednou na vstup. Záznamy každého běhu mají vlastní mezilehlé hlavy.

Referenční větev přešla z `rev-000069` na `rev-000074` s rootem `f5909e6cf304726bf17ad62a228946515a1cee599556b7931f233fe960c5ca5f`. V kontrolním o=6 prošlo v obou verzích 16 kroků replay od počátku a obnova na samostatné kopii do `rev-000013` se shodnými komponentami i novým rootem. Na finálním kódu B prošel na FAXu úplný replay 74 kroků od počátku až do měřeného rootu a samostatný Restore z rev-000074 do rev-000069 s porovnáním cílových komponent. Na FAXu se navíc při samostatné zkoušce před doplněním kontroly souběžných zápisů ověřilo všech 34 nových nativních serializací proti Pythonu v režimu `verify`, bez fallbacku. Měření používá režim `on` na obou stranách. A v tomto úseku nevolá C++ writer při převodu dokladů. B využívá stejný dostupný writer i pro ně.

Negativní testy pokrývají cizí větev, jinou nebo budoucí pozici, budoucí Turn Pro, změněné portfolio, neúplná ověření, chybějící a poškozené archivní bloky a zápis z vlastního nebo souběžného spojení. Oddělená kontrola zpracování výsledků zamítla chybějící a duplicitní ordinál, změnu mezilehlého rootu, vstupního souboru, pořadí přihlášek či losu a stav safety_stop nebo deadline_stop. Původní nástroj #2344 se nemění.

## Reprodukce

- A je přesně #2344 `baaec90d8ed95e818d0c330a7ddbf3d9ae55a086`, strom `17b3192a23e1520ee3a19d6074f60e859ab55145`. Jediným rodičem je #2342 `e72b5657ddf4b031ec279d2d1cba632cf2a3e71e` (strom `b3f21cc410647a9341d6133546c2d7e3bbfa6c7d`). `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68` je předek A, rozdíl 0/278. Kontrola přes `git rev-list --left-right --count HEAD...observed/N` na A potvrdila předky #2328–2330, #2332, #2336, #2339, #2340 a #2342. #2341 (3/2) a #2343 (1/3) zůstávají mimo. Žádné slučování ani změny ve větvích ostatních.
- B je `0afaadc580cdb680911600511470b3b31c66028e`, strom `78a18383423a1441596eaa0b462c01434d544688`. Strom `src` je `75febecb319f2f1f06f475f22cb9e1f15f773a9a`. Následující dokumentační commit nemění měřený kód. Finální SHA a stav CI jsou uvedeny v Draft PR.
- Debian 13 x86-64, kvóta 4 CPU, 16 GiB RAM. CPython 3.12.14, Pydantic 2.14.4, pydantic-core 2.50.5, SQLAlchemy 2.1.10, g++ 14.2.0. Oba worktrees používají stejný sestavený modul `_g2_canonical.cpython-312-x86_64-linux-gnu.so`, SHA-256 `e3cda1f30c7836cd2be8a0bccd597add1830084295f3cdd72436e36bcf6e7c69`, API 1. Sestavení a kontrola přes `python tools/build_gen2_canonical.py` a `python tools/build_gen2_canonical.py --check`. Prostředí a Run jsou odlišné od noci #2344. Stejné jsou pro všechna porovnání A a B v daném okně.
- Následující příkazy předpokládají absolutní cesty A a B ke dvěma worktrees, čerstvý neveřejný adresář D mimo repozitář a aktivní Python s uvedenými balíčky. Importy používají `src` měřené verze. Diagnostické skripty se vždy načítají z B.

```bash
export PYTHONHASHSEED=0 SQUASH_GEN2_CPP_CANONICAL=on SQUASH_GEN2_SLOT_WORKERS=1
export TMPDIR="$D" PYTHONPATH="$A/src:$A"
cd "$A"
python "$B/tools/make_gen2_entry_depth.py" "$D/controlled"
python tools/bench_fax_endurance.py run --label controlled --leg initial \
  --planned-seasons 4 --target-ordinal 62 --db "$D/draw.sqlite" \
  --jsonl-out "$D/weeks.jsonl" --json-out "$D/leg.json" \
  --no-verify-reopen --no-verify-restore
```

Referenční běh používá výchozí jméno `FAX v0.3 Endurance Benchmark`, svět `official_fax_world`, seed 2030001, rok 2030, W61, offset 37 a čtyři plánované sezóny. Měřená kopie byla vytvořena s mezizastávkou v o=61, otevřením, provedením stejného rozhodnutí a přechodu a SQLite backupem v o=62. Při generování v jednom běhu ověřte shodu logické Saved identity. Fyzický soubor se kvůli backupu může lišit. V každém páru musí mít kopie shodný SHA-256. Kontrola používá stejný svět, seed a kalendář s 11 syntetickými edicemi a pravidelným odstupem čtyř týdnů.

```bash
for label in A01 B01 B02 A02; do
  case "$label" in A*) root="$A" ;; B*) root="$B" ;; esac
  cd "$root"
  export PYTHONPATH="$root/src:$root"
  for spec in "0 draw.sqlite 62 1 4" "1 controlled/42.sqlite 42 2 1" \
              "2 controlled/6.sqlite 6 2 1" "3 controlled/22.sqlite 22 2 1"; do
    read -r core source ordinal decisions draws <<< "$spec"
    taskset -c "$core" python "$B/tools/bench_gen2_entry_draw.py" \
      "$D/$source" "$ordinal" "$decisions" "$draws" > "$D/$ordinal-$label.json" &
  done
  wait
done
```

Pro profily přidejte `--profile` v samostatných procesech pro A i B, pro kontrolu obnovy `--restore --replay`. Program vypíše jediný JSON až po úspěšném znovuotevření. Porovnání musí vyžadovat každý vstup a celý uspořádaný výstup. Pro každý pár lze spustit tento postup nad načtenými JSON v pořadí 6, 22, 42, 62. Chybějící nebo prázdný soubor je chyba. Na porovnání průniku ani na `compare` z #2344 se výsledek nespoléhá. Změny bezpečnostních limitů nebo validace logů #2344 zůstávají samostatným úkolem.

```python
for leg in (a, b):
    assert [w["ordinal"] for w in leg] == [6, 22, 42, 62]
    for w in leg:
        assert w.get("status", "completed") == "completed" and not w.get("stop_reason")
        expected = ["decide"] * (1 if w["ordinal"] == 62 else 2)
        expected += ["draw"] * (4 if w["ordinal"] == 62 else 1)
        assert [s["stage"] for s in w["samples"]] == expected
        ids = [row["command"] for row in w["saved"]["rows"]]
        assert len(set(ids)) == len(ids) == len(expected)
        assert w["samples"][-1]["head"] == w["saved"]["head"]
for x, y in zip(a, b, strict=True):
    for k in ("input", "source", "ordinal", "run", "branch", "players",
              "editions", "portfolio", "closed", "active_receipts", "saved"):
        assert x[k] == y[k]
    assert [s["head"] for s in x["samples"]] == [s["head"] for s in y["samples"]]
```

### Lokální kontroly

Na stromu B s `PYTHONPATH=src:.`, jedním slot workerem a `PYTHONHASHSEED=0` byly použity následující příkazy. První skupina zahrnuje i skutečné vytvoření dvousezónního portfolia, zveřejnění a první přihlášení. Druhá zahrnuje přechod mezi writery, skutečné zápasy a větev obnovenou mezi dvěma rozhodnutími.

```bash
SQUASH_GEN2_CPP_CANONICAL=verify python -m pytest -o addopts= -q \
  tests/experiment_gen2/test_entry_draw_snapshot.py \
  tests/experiment_gen2/test_portfolio_inspection_lookups.py \
  tests/experiment_gen2/test_history_lookup.py \
  tests/experiment_gen2/test_batched_receipt_history.py \
  tests/experiment_gen2/test_fax_multi_season_portfolio.py \
  tests/domain/tournaments/test_entry_portfolio.py \
  tests/application/test_native_entry_qualification.py \
  tests/experiment_gen2/test_gen2_native_encoding.py \
  tests/experiment_gen2/test_fax_regular_cutoffs.py
SQUASH_GEN2_CPP_CANONICAL=on python -m pytest -o addopts= -q \
  tests/api/test_gen2_native_entry_portfolio_fork.py \
  tests/api/test_gen2_public_entry_forecast.py \
  tests/api/test_gen2_native_entry_portfolio.py::test_portfolio_real_multi_edition_public_notice_decisions_and_play \
  tests/experiment_gen2/test_gen2_hybrid_handoff.py
```
