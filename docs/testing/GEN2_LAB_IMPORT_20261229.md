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

V [párovém testu ABBA](../../tools/gen2_perf_lab/results/20261229/portable/import-admin.json) byl na obou stranách původní runtime `a67574fa6` s měřidlem z lokálního stromu `2681efcf6`, tentýž nativní modul, CPU 0–3 a výchozí `fast` bez omezení čtenářů. Každý běh otevřel vlastní čerstvou kopii, cache souborů mohla být teplá. Hodnoty jsou mediány ze dvou vzorků na stranu. Pro reprodukci této kontroly použijte na zveřejněné větvi `05547e4f1`. Ověřili jsme totožný strom `src` i bajtovou shodu měřidel `bench_gen2_recovery.py`, `bench_gen2_portable_saved.py` a `gen2_portable_cold_probe.py`.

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

### Srovnání po návratu ve třech částech sezóny

Ve všech případech předchází exportu Restore a po něm Fork z právě obnovené hlavy. Obě větve sdílejí těla uložená v databázi, mají různá ID i kořeny. Před exportem a po importu odpovídají oba páry (ID, kořen) původním odpovědím. Všech pět přenášených tabulek souhlasí po jednotlivých hodnotách. Počet chybějících položek v pomocném indexu je uveden zvlášť. Sloupec SQLite před již zahrnuje oba zápisy, SQLite po označuje soubor naměřený před prvním otevřením.

| Zdroj | Cílová revize | Revize / těla | SQLite před, B | ZIP, B | SQLite po, B | Položky indexu před |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [W05](../../tools/gen2_perf_lab/results/20261229/portable/branches-w05.json) | 95 (W04) | 107 / 1 416 | 129 228 800 | 128 507 263 | 129 085 440 | 661 |
| [W18](../../tools/gen2_perf_lab/results/20261229/portable/branches-w18.json) | 196 (W13) | 261 / 2 319 | 330 862 592 | 329 218 120 | 330 481 664 | 1 456 |
| [W61](../../tools/gen2_perf_lab/results/20261229/portable/branches-w61.json) | 614 (W55) | 631 / 4 633 | 863 641 600 | 857 528 534 | 860 631 040 | 11 219 |

Ve W61 vzrostla velikost proti [výchozímu jednovětvovému ZIP](../../tools/gen2_perf_lab/results/20261229/portable/transfer-w61.json) o **619 B**. Soubor před exportem i po importu byl proti příslušnému jednovětvovému souboru větší o 4 096 B. Úplný otisk 4 633 těl se v obou přenosech shoduje. Rozdíl obsahuje i Restore a nové hlavičky konkrétního vstupu. Nejde o obecnou cenu každého dalšího potomka.

Na všech třech dvojicích jsme navíc porovnali původní databázi z doby **před Restore** s uzavřenou kopií **po Forku**. V původním pořadí klíčů zůstaly shodné všechny dřívější revize včetně jejich obsahu, všechna těla, metadata, prázdné koncepty a celý pomocný index. Přibyla revize obnovy a revize potomka, změnil se ukazatel rodiče a přibyl ukazatel dítěte. Ztráta obsahu pomocného indexu nastala až při přenosu. Kontrola je v oddílu `original_comparison` jednotlivých zdrojových záznamů níže.

<details>
<summary>Porovnat stav před Restore s uzavřeným výsledkem větvení</summary>

Příklad pro první dvojici. Pracuje pouze se snímky vyrobenými uvedenými příkazy nad prázdným rozpracovaným deníkem.

```bash
taskset -c 2 python - "$D/65/fax.sqlite" "$D/fork05/copy.sqlite" "$D/fork05.json" <<'PY'
import json
import sys
from pathlib import Path
from tools import compare_gen2_saved as saved

original, restored, report = map(Path, sys.argv[1:])
ident = json.loads(report.read_bytes())["identity"]
new = {ident["branch"]: ident["restored"]["head"], "perf-child": ident["fork"]["head"]}
old = {ident["branch"]: ident["source"]["head"]}
skip = [entry[0] for entry in new.values()]
if len(set(skip)) != 2:
    raise ValueError("Expected distinct new revision IDs")


def heads(db):
    return {k: [r, h] for k, r, h in db.execute(saved._QUERIES["l5_branches"])}


with saved._snapshot(original.absolute()) as (a, left), saved._snapshot(restored.absolute()) as (b, right):
    if left != ident["input"] or heads(a.db) != old or heads(b.db) != new:
        raise ValueError("Unexpected branch pointers")
    if saved._schema(a.db) != saved._schema(b.db):
        raise ValueError("Different schema")
    additions = b.db.execute(
        "SELECT branch_id,revision_id,root FROM l5_revisions WHERE revision_id IN (?,?)", skip
    ).fetchall()
    if sorted(additions) != sorted((k, *head) for k, head in new.items()):
        raise ValueError("Missing new revisions")
    positions = {}
    for branch, (revision, root) in new.items():
        entry = b.read_header(ident["run"], revision, root)
        part = b.get_json(entry["components"]["calendar_player_sporting_checkpoint"])["seqs"]["cp.events"]
        positions[branch] = [part["base"], len(part["window"])]
    if len(set(map(tuple, positions.values()))) != 1:
        raise ValueError("Different checkpoint windows")
    preserved = {}
    for key, query in saved._QUERIES.items():
        if key == "l5_branches":
            continue
        if key == "l5_revisions":
            cursor = b.db.execute(
                "SELECT * FROM l5_revisions WHERE revision_id NOT IN (?,?) ORDER BY revision_id", skip
            )
        else:
            cursor = b.db.execute(query)
        preserved[key] = saved._table(key, a.db.execute(query), cursor)

print(json.dumps(dict(before=left, after=right, old=old, new=new, preserved=preserved, positions=positions), sort_keys=True))
PY
```

</details>

#### Vytvoření obou větví

| Zdroj | Restore wall / CPU s | Znovuotevření wall / CPU s | Fork wall ms | Otevření dítěte wall / CPU s | Dosavadní špička RSS po Restore MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| [W05](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w05.json) | 15,52 / 16,18 | 10,52 / 10,81 | 2,92 | 12,04 / 12,45 | 821,2 |
| [W18](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w18.json) | 61,06 / 60,69 | 57,34 / 58,73 | 2,08 | 54,85 / 56,07 | 5 096,6 |
| [W61](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w61.json) | 19,32 / 19,24 | 3,85 / 3,83 | 2,47 | 3,18 / 3,17 | 1 289,3 |

Tento Fork se liší od [přímého založení větve ve správci kariér](GEN2_LAB_FORK_20261229.md). Kontrola starší revize již proběhla uvnitř Restore. Následující časy zachycují jednotlivé operace Portable Full v nových procesech.

| Zdroj | Část | Wall s | CPU s | RSS MiB | MiB ZIP/s |
| --- | --- | ---: | ---: | ---: | ---: |
| W05 | Náhled | 3,02 | 3,01 | 116,7 | 40,65 |
| W05 | Export | 3,23 | 3,17 | 116,7 | 37,97 |
| W05 | Validace | 35,20 | 37,83 | 704,7 | 3,48 |
| W05 | Import | 35,53 | 38,21 | 723,7 | 3,45 |
| W18 | Náhled | 10,85 | 10,74 | 118,8 | 28,94 |
| W18 | Export | 11,32 | 11,23 | 118,8 | 27,73 |
| W18 | Validace | 141,29 | 149,65 | 1 527,0 | 2,22 |
| W18 | Import | 143,35 | 150,91 | 1 523,1 | 2,19 |
| W61 | Náhled | 29,49 | 29,28 | 118,8 | 27,73 |
| W61 | Export | 24,21 | 23,96 | 118,8 | 33,78 |
| W61 | Validace | 76,70 | 91,65 | 880,6 | 10,66 |
| W61 | Import | 86,07 | 101,57 | 874,9 | 9,50 |

#### Obě hlavy v čerstvých interpretech

| Zdroj | Větev | Před wall / CPU s | Po wall / CPU s | Z toho sémantika s | Z toho audit s | VmHWM před MiB | VmHWM po MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W05 | Rodič | 14,90 / 16,27 | 13,57 / 14,77 | 10,44 | 1,31 | 637,1 | 630,8 |
| W05 | Dítě | 14,82 / 16,17 | 13,31 / 14,67 | 10,72 | 1,35 | 643,7 | 641,4 |
| W18 | Rodič | 47,36 / 51,60 | 63,47 / 67,27 | 55,77 | 3,46 | 1 441,9 | 1 443,4 |
| W18 | Dítě | 50,75 / 54,81 | 57,11 / 60,86 | 51,13 | 3,68 | 1 445,9 | 1 447,1 |
| W61 | Rodič | 29,92 / 38,05 | 30,21 / 37,92 | 15,92 | 12,22 | 874,4 | 867,4 |
| W61 | Dítě | 33,07 / 42,13 | 30,48 / 38,31 | 15,95 | 12,55 | 868,1 | 870,1 |

U větví vrácených z W18 na W13 má ZIP jen 38,4 % velikosti archivu W61 → W55. Poměr časů importu je přitom 1,67 ku 1. Zejména při prvním samostatném čtení obnovené větve se vyplatí rozdělit čas na dvě části. Pro W13 bylo sémantické ověření 55,77 s a audit 3,46 s, pro W55 pak 15,92 a 12,22 s. Počty aktivních událostí jsou 41 a 1. Výsledky se vztahují k těmto dvěma konkrétním pozicím. Jiné jsou i délka historie, obsah událostí a stav turnajů.

Sémantika a audit jsou pouze části času po importu. Zbytek tvoří konfigurace, načtení knihoven, otevření úložiště a hlavičky. Měříme maximum RSS nového programu po `exec` ze souboru `/proc/self/status`. Výsledky nejsou součtem rodiče a potomka. V každém bodě jde o jeden přenos a jeden start na kombinaci podmínek, bez vyprázdnění cache operačního systému. Na jiných CPU probíhaly místy samostatné kontroly. Časy ukazují náklady konkrétní operace, jednotlivé rozdíly před a po nejsou průkazným zrychlením nebo zpomalením.

Pro opakování použijte níže uvedený postup pro každý řádek zvlášť. W05 začíná z pozice 65 s `--age 9`, W18 z [pozice 78](GEN2_DEEP_LAB_20261229.md) s `--age 62` a W61 z pozice 121 s `--age 14`. Pro každou kopii zvolte jiný nový adresář a název výstupu. CPU 0 a 4, stejný nativní modul a stejné omezení pomocných procesů jako u měření Restore. První dvojice W05 se měřila s předchozí verzí lokálního obalu se samostatnou kontrolou uzavřeného zdroje, u W18 i W61 běžel níže uvedený postup přímo.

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
