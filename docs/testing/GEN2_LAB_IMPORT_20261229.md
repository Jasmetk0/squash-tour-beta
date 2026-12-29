# Co stojí první otevření po Portable Full

Interní reprodukce pro Radima, koordinátora a Claudea. Navazuje na [referenci FAX](GEN2_DEEP_LAB_20261229.md), [měření ZIP](GEN2_PORTABLE_SAVED_20261229.md) a [měření procesů](GEN2_LAB_WORKERS_20261229.md). Základ `a67574fa6`, stejná uložená historie i pravidla. Bez změny schématu, kontraktu důvěry nebo nastavení profilu.

## Import jedné větve W61

[Po změnách paměti](../../tools/gen2_perf_lab/results/20261229/portable/transfer-w61.json) na `c78373a79` má Full znovu **857 527 915 B** a shodný SHA-256 `709bcd50cae90f56e9609813b14df9f784320a8d52e7596402e236ba299adf6c`. Obnovená databáze před prvním otevřením má **860 626 944 B** a stejný otisk jako [dřívější import](../../tools/gen2_perf_lab/results/20261229/portable/measurements.json). Srovnání se zdrojem (863 637 504 B) prošlo pro schéma a každou hodnotu pěti tabulek, včetně 629 revizí a 4 633 komprimovaných těl. Obě prázdné tabulky Draft mají shodnou strukturu.

V šesté tabulce `l5_index` má zdroj 5 885 položek příkazů, 76 edic a 5 258 zápasů. Import má 0. Jde o [neautentizovanou vyhledávací pomůcku](../../src/beta_engine/experiment_gen2/l5store.py), kterou Full nepřenáší. Každý nalezený záznam musí projít autoritativní kontrolou. Porovnání všech šesti tabulek používané pro shodu dvou simulací by zde správně selhalo. Zůstává beze změny.

| Operace | Wall s | CPU s | Max. RSS MiB | MiB archivu/s |
|---|---:|---:|---:|---:|
| Preview | 21,94 | 21,45 | 79,4 | 37,28 |
| Export | 21,88 | 21,55 | 79,2 | 37,38 |
| Validate | 120,33 | 119,32 | 1 266,1 | 6,80 |
| Import | 112,45 | 111,06 | 1 256,7 | 7,27 |
| Nový proces po importu | 92,13 | 91,29 | 1 246,5 | — |

Každá fáze běžela jednou v samostatném Pythonu na CPU 3, `fast` se sériovými limity z reference. První start včetně konfigurace trval 92,13 s, z toho 69,64 s sémantické otevření a 20,46 s následný audit checkpointu. Celý obal včetně kopií, kontrol a procesu spouštějícího měření spotřeboval 392,54 CPU s. Nejde o cenu jediného uživatelského příkazu.

## Stejná hlava v Adminu po přenosu

V [párovém testu ABBA](../../tools/gen2_perf_lab/results/20261229/portable/import-admin.json) byl na obou stranách původní runtime `a67574fa6` s měřidlem z `2681efcf6`, tentýž nativní modul, CPU 0–3 a výchozí `fast` bez omezení čtenářů. Každý běh otevřel vlastní čerstvou kopii, cache souborů mohla být teplá. Hodnoty jsou mediány z dvou vzorků na stranu.

| Vstup | První otevření s | Další projekce s | CPU stromu s | Špička RSS / PSS stromu MiB | Pomocníci |
|---|---:|---:|---:|---:|---:|
| Uložený originál | 27,76 | 1,09 | 98,26 | 2 726 / 2 689 | 3 |
| Výstup Full před otevřením | 67,15 | 0,94 | 79,66 | 1 248 / 1 246 | 0 |

CPU celého stromu zahrnuje kopírování a verifikaci. RSS i PSS jsou nejvyšší souběžné součty při cílové periodě 250 ms, nikoli součet maxim různých procesů. PSS rozpočítává sdílené stránky. Počet zásahů do indexu klesl ze 159 na 0, přibylo 159 vyhledávání průchodem. Čítače hlavního procesu nezachycují práci přesunutou do dětí. Mezi soubory se liší také rozložení stran a počáteční režim žurnálu. Tento test proto měří rozdíl dvou běžných cest. Samotnému indexu nelze přiřadit všech 39,39 s.

V obou kopiích zůstalo stejných 81 segmentů ve stránce a konci sekvence 424 uzavřených událostí. Přečtení adresáře spotřebovalo 670 472 B podle čítače úložiště. Soubor dvojic (ID zápasu, digest segmentu) obsahuje 5 258 prvků a má stejný otisk na obou stranách. Ukazuje, kde lze plánovat paralelní validace. Klíče segmentu samy neprokazují pořadí ani vlastníka konkrétního výsledku.

### Jak měření zopakovat

Pro přenos použijte běžné sériové [nastavení laboratoře](GEN2_DEEP_LAB_20261229.md) a soukromý adresář `D`. První pokus zachytil kopii před otevřením v lokálním obalu. Stejnou možnost poskytuje `--keep-import`. Ověřte úspěšný konec i `restored_sha256_before_open` před použitím souboru. Při chybě považujte celý pracovní adresář za neověřený. Potom v čistém prostředí aktivujte pouze profil `fast`, bez ručních hodnot pro počty workerů. Vyberte stejný checkout pro obě strany.

```bash
taskset -c 3 python -m tools.bench_gen2_portable_saved "$D/121/fax.sqlite" \
    --keep-import "$D/import61" > "$D/import61.json"
(
  unset SQUASH_GEN2_MAX_READERS SQUASH_GEN2_ARCHIVE_READERS SQUASH_GEN2_SLOT_WORKERS
  unset BETA_ENGINE_MATCH_WORKERS SQUASH_GEN2_MATCH_WORKERS
  export SQUASH_GEN2_PROFILE=fast
  i=0
  for x in 121 import61 import61 121
  do
    i=$((i + 1))
    taskset -c 0,1,2,3 python -m tools.bench_gen2_recovery "$D/$x/fax.sqlite" \
      --open-only > "$D/admin-$i-$x.json" || exit 1
  done
)
```

Úplný přenos [dvou větví W05](../../tools/gen2_perf_lab/results/20261229/portable/branches-w05.json) po Restore na revizi 95 a Fork zachoval 107 revizí a 1 416 těl. Archiv měl 128 507 263 B. Čerstvé interprety po importu potvrdily obě hlavy a oba audity. Rodič potřeboval 13,57 s a 630,8 MiB, potomek 13,31 s a 641,4 MiB podle Linux VmHWM. [Před přenosem](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w05.json) to bylo 14,90 s a 14,82 s. Z jednoho měření každé dvojice nelze usuzovat na zrychlení. V tomto bodě se ještě nerozhoduje o kvalifikaci do Finals.

### Portable Full po Restore a Fork

Navazuje na `--age 9 --fork --cold-branches --keep "$D/fork05"` a jeho výstup `$D/fork05.json`. V kořeni repozitáře použijte stejné prostředí s Pythonem 3.12 a stejný soukromý adresář jako u Recovery. Zdroj musí být zavřený bez WAL, SHM a journalu. Sonda potřebuje volné místo na kopii, archiv a staging.

```bash
taskset -c 0,4 python - "$D/fork05/copy.sqlite" "$D/fork05.json" > "$D/transfer05.json" <<'PY'
import contextlib, json, sqlite3, sys, tempfile
from pathlib import Path
from tools import bench_gen2_portable_saved as full, bench_gen2_recovery as recovery, compare_gen2_saved as saved
source, report = map(Path, sys.argv[1:])
before = json.loads(report.read_text())
identity = before["identity"]
heads = {identity["branch"]: identity["restored"]["head"], "perf-child": identity["fork"]["head"]}
if any(len(set(pair)) != 2 for pair in zip(*heads.values(), strict=True)): raise ValueError("Distinct heads required")
for key in ("restored", "fork"):
    probe = before["cold_branches"][key]
    if [probe["head"], probe["head_root"]] != identity[key]["head"]: raise ValueError(key)
with tempfile.TemporaryDirectory() as name, saved._snapshot(source.absolute()) as (a, digest):
    target = Path(name).resolve() / "restored.sqlite"
    transfer = full.run(source, target.parent)
    if transfer["verified_heads"] != heads or transfer["source_sha256"] != digest: raise ValueError("Source changed")
    transfer["cold_branches"] = recovery._cold_branches(target, identity, "perf-child")
    with contextlib.closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True, autocommit=False)) as b:
        if b.execute("PRAGMA integrity_check").fetchall() != [("ok",)]: raise ValueError("Integrity check failed")
        if saved._schema(a.db) != saved._schema(b): raise ValueError("Schema changed")
        tables = {k: saved._table(k, a.db.execute(q), b.execute(q)) for k, q in saved._QUERIES.items() if k != "l5_index"}
        index = {}
        q = saved._QUERIES["l5_index"]
        for label, db in (("source", a.db), ("imported", b)):
            index[label] = saved._table("l5_index", db.execute(q), db.execute(q))
            index[label + "_kinds"] = dict(db.execute("SELECT kind, count(*) FROM l5_index GROUP BY kind"))
        index["identical"] = index["source"] == index["imported"]
        if not index["source"]["rows"] or index["imported"]["rows"]: raise ValueError("Unexpected index contents")
print(json.dumps(dict(transfer=transfer, tables=tables, index=index), sort_keys=True, indent=2))
PY
```

`transfer.phases.cold` měří původní kontrolu primární větve. `transfer.cold_branches` obsahuje dva další postupné starty po importu, každý v novém interpretu s vlastním auditem checkpointu. Operační systém může podržet data v cache. Časový limit každého z těchto dvou procesů je 120 s.

`tables` porovnává všechna pole pěti tabulek včetně typů, pořadí podle primárního klíče a každého komprimovaného těla. Sonda vyžaduje úplný přenos této konkrétní kopie včetně všech BLOB. Obecný Full může vynechat nedosažitelné objekty. `index` samostatně vykazuje otisky obou tabulek `l5_index` a počty podle druhu. Pro tento pokus vyžadujeme neprázdný zdroj a prázdný index po importu. Na W05 bylo ve zdroji 379 položek cmd, 6 ed a 276 match, po importu 0. Jde o shodu pěti tabulek. Původní přísná kontrola šesti tabulek pro jednu větev zůstává samostatná.

## Co vysvětluje rozdíl po importu

Pro druhé porovnání jsme nechali obě ramena číst **tentýž soubor po Full**, před prvním otevřením. A je strom `src` z `b5119e4af`. B má lokální experiment `03f57351d` pouze v plánování pomocných čtenářů. Zdrojové otisky a data níže pocházejí z lokálního pokusu. Změna se do enginu nepřenáší.

Na začátku `load_readers._suggested` se při prázdném seznamu návrhů, chybějících řádcích druhu `match` a rozpočtu pro pomocníky projdou klíče segmentů `cp.events`. Pro hledané edice se navrhne segment nejvyššího číselného kola hlavní soutěže. Zbytek plánování, ověřování jednotlivých událostí i vrácení výsledků vykoná dosavadní čtečka. Experiment nic nezapisuje do `l5_index`. Nápověda pro plánování nemůže potvrdit výsledek, vlastníka ani nepřítomnost zápasu.

| Vstup a pomocníci B | Otevření A → B s | CPU celé úlohy A → B s | Nejvyšší součet RSS A → B MiB | Nejvyšší součet PSS A → B MiB | Rychlejší B |
|---|---:|---:|---:|---:|---:|
| [Import, 1](../../tools/gen2_perf_lab/results/20261229/portable/hints-two.json) | 72,66 → 44,65 | 87,84 → 89,24 | 1 254 → 1 857 | 1 250 → 1 838 | 2/2 |
| [Import, 2](../../tools/gen2_perf_lab/results/20261229/portable/hints-three.json) | 68,51 → 32,14 | 81,91 → 87,60 | 1 248 → 2 334 | 1 246 → 2 305 | 2/2 |
| [Import, 3](../../tools/gen2_perf_lab/results/20261229/portable/index-hints.json) | 72,87 → 28,75 | 87,29 → 95,62 | 1 249 → 2 765 | 1 246 → 2 724 | 4/4 |
| [Původní W61, 3](../../tools/gen2_perf_lab/results/20261229/portable/hints-present.json) | 28,57 → 29,12 | 101,01 → 99,29 | 2 808 → 2 665 | 2 767 → 2 623 | 1/2 |

Mediány. Obě ramena měla shodný limit čtenářů `SQUASH_GEN2_MAX_READERS` (2, 3 nebo neurčený). Počet pomocníků uvádí pozorované procesy `spawn_main`. V A na importu byl vždy nulový. Na původním W61 pracovaly v obou ramenech tři pomocné procesy a index zaznamenal 159 zásahů. Na přenesené kopii bylo vždy 159 minutí a 159 průchodů. Pořadí ABBA, u importu s výchozím počtem čtenářů ABBA BAAB. Mezi třetím a čtvrtým během kontroly původní W61 došlo k obnovení spojení s prostředím. Výsledek této kontroly je neprůkazný.

[Samostatné trasování](../../tools/gen2_perf_lab/results/20261229/portable/reader-trace.json) přiřadilo každou dokončenou validaci spotřebované odpovědi čtečky. Zaznamenávali jsme zahájení i dokončení v rodiči a dětech, pořadí vyžádaných digestů a převzetí výsledku. Pro původní uložený W61 i experiment po importu proběhly dva průchody vždy se třemi pomocníky. V hlavním procesu skončilo podle rozvrhu pět až sedm z 83 kontrol. Ve všech případech bylo navrženo a skutečně spotřebováno všech 83 různých událostí v témže pořadí požadavků, celkem 1 470 výsledků a 1 455 636 756 rozbalených bajtů. Nedošlo k přerušení ani zahození rozpracované validace. Toto zjištění platí pro tuto historii a konkrétní rozvrhy. Změna pořadí callbacků by zde žádnou z těchto validací neodstranila.

### Celý přenos s jedním pomocníkem

[Čtyři celé přenosy v pořadí ABBA](../../tools/gen2_perf_lab/results/20261229/portable/portable-hints.json) použily stejný výchozí W61 a limit dvou čtenářů na obou stranách. Každý průchod vytvořil totožnou binární podobu archivu i databáze před prvním otevřením. Prošla kontrola pěti tabulek a samostatného obsahu obou indexů. Ve variantě B byl při validaci, importu a prvním otevření pozorován právě jeden pomocník. Při Preview a exportu žádný.

| Fáze | Wall A → B s | Změna | CPU všech procesů A → B s | Nejvyšší součet PSS A → B MiB |
|---|---:|---:|---:|---:|
| Preview | 23,55 → 25,63 | +8,9 % | 24,06 → 26,10 | 99 → 98 |
| Export | 23,98 → 22,23 | −7,3 % | 24,35 → 22,72 | 99 → 99 |
| Validate | 103,83 → 75,05 | −27,7 % | 117,42 → 119,47 | 1 273 → 1 848 |
| Import | 104,88 → 80,01 | −23,7 % | 121,45 → 125,28 | 1 265 → 1 844 |
| Nový proces | 78,58 → 51,92 | −33,9 % | 95,34 → 97,44 | 1 258 → 1 802 |

Wall je interval operace uvnitř procesu, stejně jako v první tabulce. CPU je změna `RUSAGE_CHILDREN` nad voláním `_phase` v rodiči. Zahrnuje start, ukončení a pomocníky každé fáze. U PSS se počítá i rodič, od 50 ms po startu fáze po její ukončení při vzorkování v cílové periodě 250 ms. Tyto intervaly se při opakování musí rozlišit. Při Preview a exportu se směr rozdílu mezi dvojicemi obrátil. Změnu jejich času proto nelze přisoudit plánování čtenářů. U posledních tří operací klesl čas v obou dvojicích. Změna CPU byla u každé z nich jednou kladná a jednou záporná.

### Rozhodnutí

**Ponechat jako experiment.** Chybějící index sám o sobě neidentifikuje import. Rozhodnutí o paralelismu musí zohlednit další otevřené kariéry, souběžné přenosy a rezervu hlavního procesu. Už s jedním pomocníkem stoupla špička PSS při otevření o 47 %, se třemi o 119 %. Přínos v latenci se dostavuje za cenu větší současné alokace. Pro další test má smysl explicitně rozpočtovat jednoho pomocníka přes celou aplikaci a měřit dvě souběžná otevření na cílovém stroji s 8 GB.

Pro zopakování použijte shodnou databázi z `--keep-import`, stejné CPU 0–3, `PYTHONHASHSEED=0`, profil `fast` bez jiných přepínačů, [stejnou sondu stromu procesů](GEN2_LAB_WORKERS_20261229.md) a pořadí z příslušného souboru JSON. Před každým párem znovu ověřte otisk souboru. Pouze při omezení pomocníků nastavte u obou ramen stejný `SQUASH_GEN2_MAX_READERS`. Pro skutečné srovnání A/B je zapotřebí také [izolovaný experiment H](GEN2_LAB_REPRO_20261229.md) pro rameno B. Samotné zvýšení limitu v A bez návrhů práci mezi procesy nerozdělí.
