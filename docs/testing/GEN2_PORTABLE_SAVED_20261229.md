# Gen II · Full Archive na skutečném Saved FAX · 29. 12. 2026

Interní měření pro koordinátora a Claudea. Základ `buuk@a67574fa6f28b89820ff3126b68d9f07d05cae7f`, beze změny formátu Portable, L5, pravidel, populace nebo RNG. Platí [Master §§24 a 31.41](../../SQUASH_ENGINE_MASTER_VISION.md) a rozhodnutí Radima. Měříme lokální Full Archive ve standalone režimu `new`. Síťové přenosy, HTTP, Windows, Compact, Custom a další importní režimy zůstávají mimo výkonnostní vzorek.

**Doporučení pro koordinátora a Claudea.** K samostatné revizi doporučujeme změnu, která při zápisu ZIP drží velká neměnná těla odkazem. Na W61 klesl medián špičkové RSS při výpočtu Preview o 18,0 % a při exportu o 19,9 %. Archiv, obnovená historie a logy se shodují. Větší špička při obnově zůstává v sémantickém otevření a auditu historie.

## Naměřený rozsah

| Saved | Zápasy | Revize | Bloby | Zdroj B | ZIP B | Obnovená DB B |
|---|---:|---:|---:|---:|---:|---:|
| W05 | 276 | 105 | 1 416 | 129 224 704 | 128 506 736 | 129 081 344 |
| W06 | 458 | 116 | 1 483 | 149 417 984 | 148 655 336 | 149 282 816 |
| W11 | 1 087 | 173 | 1 817 | 226 304 000 | 225 096 922 | 225 964 032 |
| W19 | 1 913 | 273 | 2 400 | 340 688 896 | 338 235 000 | 339 587 072 |
| W61 | 5 258 | 629 | 4 633 | 863 637 504 | 857 527 915 | 860 626 944 |

Každá buňka v další tabulce uvádí **wall s / CPU s / peak RSS MiB**. W11 obsahuje oba kontrolní průchody v pořadí A1 a A2. Řádek W61 ZIP je úplný průchod s kandidátem. Propustnost prvních čtyř operací v MiB/s, dílčí časy cold v ns, velikosti a SHA-256 jsou v [měřeních](../../tools/gen2_perf_lab/results/20261229/portable/measurements.json).

| Saved | Preview | Export | Validate | Import | Cold |
|---|---:|---:|---:|---:|---:|
| W05 | 2,78 / 2,75 / 57,16 | 3,56 / 3,46 / 57,31 | 12,18 / 12,10 / 433,84 | 10,20 / 10,10 / 431,14 | 7,46 / 7,46 / 417,87 |
| W06 | 3,58 / 3,55 / 65,39 | 3,61 / 3,40 / 65,68 | 21,31 / 20,53 / 892,65 | 19,84 / 18,45 / 885,00 | 14,90 / 14,62 / 885,07 |
| W11 A1 | 5,63 / 5,62 / 70,35 | 8,69 / 8,23 / 70,53 | 47,08 / 45,62 / 1310,88 | 41,61 / 40,93 / 1298,39 | 35,01 / 34,74 / 1339,27 |
| W11 A2 | 5,18 / 5,12 / 70,34 | 6,24 / 6,04 / 70,44 | 42,12 / 41,95 / 1297,14 | 54,52 / 54,20 / 1298,94 | 37,38 / 36,82 / 1318,42 |
| W19 | 8,14 / 8,13 / 71,39 | 10,00 / 9,71 / 72,33 | 27,31 / 26,89 / 638,59 | 28,48 / 27,90 / 648,47 | 18,27 / 17,76 / 665,05 |
| W61 | 22,98 / 22,47 / 100,81 | 29,72 / 26,79 / 99,18 | 132,36 / 129,62 / 1304,85 | 126,19 / 123,96 / 1310,02 | 115,34 / 113,05 / 1312,47 |
| W61 ZIP | 21,80 / 21,32 / 79,84 | 23,43 / 22,51 / 79,83 | 144,31 / 139,56 / 1306,36 | 141,50 / 138,71 / 1302,31 | 120,47 / 118,72 / 1289,50 |

W61 na původním enginu zahrnovala 5 258 zápasů. Cold po importu trval 115,34 s, z toho 90,37 s sémantické otevření a 22,57 s audit. Špička dosáhla 1 343 968 KiB. Kompletní měření kandidáta `ZIP` použilo stejný Saved vstup. Obě obnovené DB měly před otevřením shodných 860 626 944 B a SHA-256 `225166ff2baf75a97b57a93dab72ff12a3d88e9448903c2a3d19beef80b626ed`.

[Kontrola obou importů W61](../../tools/gen2_perf_lab/results/20261229/portable/restored-pair-w61.json) ověřila shodu všech šesti tabulek a potom znovu ověřila společnou historii, všech 628 příkazů, 4 633 těl a úplné záznamy 5 258 zápasů. Napříč těmito zápasy je 288 597 rally, 571 936 událostí časové osy a 571 936 přechodů výdrže. Postup zálohy byl stejný jako na W05. Po předání dvou importů pomocí `--keep` lze na samostatných uzavřených zálohách spustit `python -m tools.compare_gen2_saved A.sqlite B.sqlite --matches 5258`.

Za běhu W61 host dosáhl cgroup limitu 16 GiB včetně souborové cache. Ve vzorku v 00:58:49 UTC tvořila cache asi 10,4 GB a anonymní paměť asi 5,6 GB. K vynucenému ukončení měřicích procesů nedošlo. Plné průchody W61 měly samostatný limit adresního prostoru 3,5 GiB a výhradně exportní páry W61 1 GiB.

## Co znamenají čísla

- Linux x86-64, CPython 3.12.14, SQLite 3.53.1. Každá operace v samostatném procesu na jednom logickém CPU 3. Host současně zpracovával jiné úlohy na ostatních CPU. Systémová cache souborů se nečistila. Uvedené CPU zahrnuje vlákna aktuálního procesu. RSS je procesní maximum z `getrusage` během života pracovníka.
- Fáze Preview vytváří shodný ZIP proud pro SHA-256 bez cílového souboru. Export zahrnuje nový výběr Saved dat a publikaci do nového souboru. Validate a Import zahrnují každý samostatné úplné ověření, sestavení dočasné SQLite, sémantické otevření všech větví a kontrolu checkpointů. Import přidává bezpečné vytvoření souboru v režimu `new`. Propustnost v MiB/s je poměr fyzické velikosti ZIP souboru a času celé operace.
- Cold měří nové otevření primární větve po samostatném importu včetně konfigurace, sémantického otevření, auditu, další kontroly hlavy a uzavření. Dílčí časy `cold_open_phases` končí prvním auditem. Rozdíl obsahuje závěrečné kontroly i správu zdrojů. Tato cesta sama o sobě neprovádí nové sportovní přehrání příkazů od kořene.
- Časování nezahrnuje spuštění procesu, načtení měřicího modulu, kopírování vstupu ani následné porovnání SQLite. U prvních čtyř fází se veřejný modul Portable načte před spuštěním časovače. Odložené importy uvnitř produkčních volání se započítávají. Profiler běží výhradně v odděleném průchodu, přidává režii a typicky nevidí práci ostatních vláken. Časy vnořených funkcí se překrývají.
- Po shodě Preview, Export a Validate se kontroluje potvrzení importu, původní i obnovené hlavy, všechny řádky revizí včetně hlaviček, každý přenesený komprimovaný blob proti původnímu obsahu včetně uložených zápasů a následné otevření s auditem. Full nepřenáší osiřelé bloby, lokátory, cache, kotvy ani Draft. Porovnáváme proto skutečně přenesené řádky. SHA-256 celé obnovené DB se snímá před prvním otevřením, protože běžný L5Store mění režim žurnálu.
- Na tomto Linuxu může nově spuštěný proces začít s vysokou hodnotou `ru_maxrss` po rodiči. Vyřadili jsme pilot opakovaného volání ze stejného dlouho běžícího Pythonu, kde se po náročném importu opakovalo 119 376 KiB i u menších archivů. Zveřejněné průchody mají každý vlastní lehký rodičovský proces.

## Profil a obnova

- [Samostatný profil W05](../../tools/gen2_perf_lab/results/20261229/portable/diagnostics.json) zachytil při exportu 3,10 s z 3,27 s v `_stream_blobs_into_zip`. Vnořené ověření `_verify_decoded` zabralo 2,38 s a samotné volání dekomprese zlib 1,73 s. ZIP ukládá již komprimovaná těla jako `ZIP_STORED`. Mezi nákladné kroky patří ověření rozbaleného obsahu a SHA-256. Opakovaná komprese každého blobu se zde neprovádí.
- Během Validate W05 zabrala příprava SQLite 3,12 s, kontrola větve 11,79 s z celkových 15,21 s. V kontrole větve zabralo `_load_head` 6,00 s a `audit_checkpoint` 3,16 s. Import je podobný se 3,26 s na sestavení SQLite a 10,90 s na kontrolu větve. Překrývající se funkční profily se nesčítají. V exportu uvádíme globální čas zlib zvlášť. U některých C volání při pozdějších fázích hlásil cProfile vyšší self než cumulative, pro výklad těchto fází používáme celé Python funkce.
- Samostatné sledování alokací W06 končí za `_stage_sqlite_from_zip` před sémantickým otevřením. 1 481 menších těl a dvě velká přenesená po částech dala maximum 8 070 752 B alokací sledovaných Pythonem a 63 648 KiB procesní RSS do konce tohoto kroku. Celé neprofilované ověření skončilo na 914 072 KiB. Velkou špičku je třeba hledat v pozdějším ověření historie.
- W11 měla 25 aktivních událostí. Po importu zabralo sémantické otevření 28,13 a 30,41 s, audit 5,19 a 5,49 s. Na delší W19 zůstala jediná aktivní událost ze 184 a příslušné časy byly 6,38 a 9,98 s. Počet uložených zápasů sám nevystihuje cenu otevření. Pro další párovou analýzu jsou důležité i přechody aktivních událostí do archivu.
- [Nezávislá kontrola W05](../../tools/gen2_perf_lab/results/20261229/portable/restored-pair-w05.json) použila `tools.compare_gen2_saved` z `7debf7f24` nad dvěma samostatnými importy ze základního a profilovaného průchodu. Po cold otevření vznikla z každého importu vlastní SQLite záloha přes `Connection.backup` s `journal_mode=DELETE`. Proto mají zálohy vlastní otisky odlišitelné od SHA-256 před otevřením. Všech šest tabulek bylo shodných, včetně 105 revizí, 104 příkazů a 1 416 znovu ověřených těl. Počet 276 zápasů odpovídá původnímu měření. Kontrola zahrnula 13 793 rally, 27 310 událostí časové osy a 27 310 přechodů výdrže.

## Pokus se zápisem ZIP

Lokální hlavička ZIP se po zápisu dat přepisuje. Původní `_MemberWindowHashStream` zkopíroval hlavičku i již komprimované tělo do jednoho `bytearray`. Profilování na W11 zachytilo 136 předaných neměnných těl velikosti alespoň 256 KiB. V součtu to bylo 204 978 856 B z 224 344 504 B uložených těl. Na největším z nich (6 682 150 B) vzrostla sledovaná živá halda během samotného `write` z 10 117 630 na 16 799 656 B. Na W61 tvořily řádky od 256 KiB celkem 94,1 % komprimovaných dat. Celý ZIP měl 99,3 % velikosti zdrojové SQLite.

Varianta B drží velké koncové `bytes` odkazem a běžné opravy hlavičky provádí v původním bufferu. Při zásahu do těla nebo jiném zápisu za hlavičku přejde zpět na společný měnitelný buffer. Přepisovatelným vstupům včetně readonly pohledů nepřisuzuje neměnnost. Archivní rozpočet, pozice a hash zahrnují obě části. Krátký zápis či výjimka při kterémkoli ze dvou zápisů znemožní opakovaný commit a vydání hashe. B nemění formát, validaci, manifest, kompresi ani pořadí bajtů.

Párový běh používá stejné volání `_phase` pro první dvě fáze plného příkazu a po každé dvojici kontroluje souborové SHA-256, kompletní Preview a očekávané hlavy. Pro reprodukci lze ponechat všechny fáze. Základ A používá `src` z `a67574fa6`, B jen změnu v `portable/container.py`. Pro každý Saved vstup spustit v pořadí A / B / B / A, každou dvojici z nového Pythonu. V [párových datech](../../tools/gen2_perf_lab/results/20261229/portable/zip-pairs.json) je B vždy pokus s oknem ZIP. V [celých průchodech](../../tools/gen2_perf_lab/results/20261229/portable/measurements.json) se pro odlišení od vyřazeného pokusu s životností používá název `ZIP`.

Výsledky níže uvádějí mediány dvou průchodů na variantu. Každý jednotlivý vzorek B měl nižší peak RSS než oba jeho protějšky A ve stejné fázi.

| Saved | Fáze | RSS A KiB | RSS B KiB | Změna RSS | Změna CPU | Změna wall |
|---|---|---:|---:|---:|---:|---:|
| W11 | Preview | 71 962 | 65 198 | −9,40 % | +0,68 % | +1,17 % |
| W11 | Export | 72 118 | 65 136 | −9,68 % | +1,26 % | +45,40 % |
| W19 | Preview | 74 314 | 67 892 | −8,64 % | −7,79 % | −10,17 % |
| W19 | Export | 74 148 | 67 252 | −9,30 % | −14,34 % | −24,99 % |
| W61 | Preview | 101 518 | 83 264 | −17,98 % | −13,21 % | −14,12 % |
| W61 | Export | 101 694 | 81 462 | −19,89 % | −13,11 % | −13,21 % |

Na W11 snížila změna maximum haldy sledované přes `tracemalloc` ze 16 810 048 na 11 402 240 B (−32,2 %). Při zápisu největšího těla ukázal měřicí bod 10 116 242 B před a 10 116 118 B po zápisu. Diagnostika samostatně obalila `write` a těsně před ním a po něm snímala `get_traced_memory()`, `/proc/self/status` a `getrusage`. Do počtu 137 velkých zápisů patřila i metadata. Totožnost objektu se vstupem u 136 neměnných těl byla ověřena při předání do zápisu. Čas a peak RSS v tabulce pocházejí z oddělených běhů bez této instrumentace.

Časovou úsporu nelze z těchto párů slíbit. W11 Export B2 trval 11,63 s při 6,19 s CPU, zatímco A1 a A2 trvaly 5,87 a 6,58 s. W19 naopak vykázala delší čekání na A2. V plném průchodu W61 trvaly následné Validate, Import i Cold ve druhém běhu déle, přestože příslušný kód a vstup byly stejné. Běhy sdílely disk i host s dalšími úlohami. Pozorovaný přínos se opírá o nižší špičku RSS a prokázanou odstraněnou kopii. Celkové RSS zahrnuje také chování alokátoru a načasování dalších alokací, takže jeho rozdíl nelze ztotožnit s velikostí jednoho těla.

### Chybové chování a hranice

- V základní i změněné implementaci musí `write` vrátit přesný počet bajtů. Krátký zápis a `None` vyvolají `storage_unavailable`, výjimka ze sinku projde z okna ven. Po nedokončeném zápisu zůstávají další `commit_window` i `finalize` blokované a nedostaneme platný digest. Nově tento stav platí pro obě části včetně selhání až při zápisu celého těla po úspěšné hlavičce.
- Chyba `flush()` nastává až po úspěšném commitu. Ani před změnou, ani po ní první chybující `finalize` digest nevrátil. Další `finalize` může zkusit pouze flush znovu, bez dalšího zápisu a opakovaného hashování dat.
- [Cílené testy](../../tests/experiment_gen2/test_gen2_portable_member_window.py) ověřují přesný výstup proti přímému ZIP, vynucený ZIP64 s nižší hranicí, měnitelné vstupy, přepis napříč hlavičkou i velkým tělem, částečné zápisy, oba limity a opakovaný commit. Generované stopy seek/write používají seed 231. Fyzický ZIP přesahující 4 GiB zde měřen nebyl.

### Cílené ověření

Všech 18 nových testů okna ZIP prošlo na kandidátovi. Na původním enginu prošlo 15 společných případů. Tři případy selhání až ve druhé části zápisu patří pouze k nové implementaci. Vedle toho prošlo 12 testů měřicího nástroje a 8 testů ověřování proudů. Na malé čtyřvětvové kariéře měly dvě verze měřicího nástroje shodné otisky zdroje, archivu a obnovené DB i všechny hlavy. Dodatečný širší průchod s E2E, Custom, Compact a nezávislou kopií jsme po 20 případech přerušili kvůli rezervaci CPU pro další měření. Výsledek nezapočítáváme jako dokončenou sadu.

```bash
PYTHONPATH=src:. python -m pytest -q -o addopts="" \
  tests/experiment_gen2/test_gen2_portable_member_window.py \
  tests/experiment_gen2/test_gen2_portable_saved_probe.py \
  tests/experiment_gen2/test_gen2_portable_stream_verification.py
```

## Vyřazené pokusy

1. V `portable/staging.py` jsme zkusili vložit `del rt, chain` před `gc.collect()` ve funkci `_verify_one_branch`. Při validaci W05 a W06 jsme zachytili `weakref.ref(rt)` při otevření a sledovali RSS při vstupu do auditu a po něm. Odkaz na runtime po uzavření před auditem skutečně zanikl. Dosavadní maximum RSS na konci auditu W05 dosáhlo 443 740 proti 402 256 KiB a W06 914 176 proti 902 016 KiB. Celá W11 v pořadí A1 / B1 / B2 / A2 měla shodný archiv i obnovenou DB ve všech průchodech. Medián peak RSS Validate klesl o 2,8 %, Import o 1,3 %. Při druhém importu byla B dokonce nad oběma A a nezměněný Cold kolísal o 2,0 %. Přínos je neprůkazný. Změnu jsme vyřadili.
2. Na všech 1 817 skutečných tělech W11 jsme zkusili různou velikost vstupního řezu v `packed_blob._verify_decoded` při stejném výstupním limitu 256 KiB. Při zmenšení vstupu z 256 KiB na 16 KiB klesl součet délek `unconsumed_tail` ze 684 095 851 B na 81 327 B, počet volání zlib vzrostl z 8 445 na 15 223. Součet délek vypovídá o práci s dočasnými daty, neměří současně živou paměť. Bez zřetelného poklesu RSS v této izolované diagnostice jsme bloky ponechali.

## Reprodukce

1. Vygenerovat stejnou FAX kariéru podle oddílu Měřicí podmínky v `docs/testing/GEN2_DEEP_LAB_20261229.md` na laboratorní větvi. W05, W06, W11, W19 a W61 odpovídají uzavřeným kopiím z cílů 65, 66, 71, 79 a 121. Ověřit, že vedle DB nezůstal žádný WAL, SHM ani žurnál. Sdílené nebo živé Save nejsou vhodné vstupy. Kopie, archivy a úplné logy zůstávají mimo Git.
2. V prostředí projektu s ověřeným lokálním modulem spustit následující příkazy z kořene repozitáře. `DB` označuje vytvořenou kopii a `TMPDIR` adresář pro dočasnou práci na disku s dostatkem volného místa. Pro Portable byl nativní modul sestaven samostatně z téhož základu, jeho SHA-256 je v `measurements.json` pod `native_sha256`. Přepínač `--keep` přijímá pouze nový adresář a ponechá v něm místní kopie pro nezávislou kontrolu.
3. Pro porovnání se stejným nástrojem nad jinou revizí předat před tečku v `PYTHONPATH` její absolutní cestu `src` s odpovídajícím ověřeným nativním modulem. Každý průchod vyžaduje čerstvý proces. Před vyhodnocením musí souhlasit SHA-256 zdroje, archivu a obnovené DB před otevřením, velikosti, počty revizí a blobů, všechny hlavy větví a historický kontrakt RNG.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1
python tools/build_gen2_canonical.py --check
taskset -c 3 python -m tools.bench_gen2_portable_saved "$DB" > measured.json
taskset -c 3 python -m tools.bench_gen2_portable_saved "$DB" --profile > diagnostic.json
```

[Benchmark](../../tools/bench_gen2_portable_saved.py) využívá stávající [kontroly potvrzení přenosu](../../tools/bench_gen2_portable_archive.py) a [ověření cold reopen](../../tools/gen2_portable_cold_probe.py). Původní generátor vícevětevné kariéry s krátkými sezonami se nemění. Historická větev `origin/codex/storage-lab-2476-0320f712@4297c6753` ověřovala alternativní fyzické bloky detailů a syntetický ZIP64. Zde měříme produkční v1. Větev `origin/perf/deep-lab-0320f712-20261228@e9eaed039` poskytla metodický vzor pro oddělení pracovních procesů a důkazů.

Samostatné páry pro kontrolu paměti lze zopakovat bez dalších fází podle následujícího výřezu. `BASE` a `CANDIDATE` jsou absolutní adresáře příslušných checkoutů s lokálně sestaveným nativním modulem. Spuštění z kořene větve s benchmarkem po nastavení prostředí výše vypíše jednu řádku JSON na průchod. Před porovnáním vyžadujte stejný zdroj, archiv a hlavy ve všech čtyřech řádcích.

```bash
for tree in "$BASE" "$CANDIDATE" "$CANDIDATE" "$BASE"; do
  PYTHONPATH="$tree/src:." taskset -c 3 python - "$DB" <<'PY'
import json, shutil, sys, tempfile
from pathlib import Path
from tools.bench_gen2_portable_saved import _check_files, _closed_digest, _phase

db = Path(sys.argv[1])
identity, before = db.lstat(), _closed_digest(db)
with tempfile.TemporaryDirectory() as work:
    root, phases = Path(work).resolve(), {}
    copy = root / "source.sqlite"
    shutil.copyfile(db, copy)
    if _closed_digest(copy) != before:
        raise RuntimeError("Copy changed")
    preview = _phase(root, "preview", phases, profile=False)
    result = _phase(root, "export", phases, preview, profile=False)
    if result != preview or (root / "full.sqg2").stat().st_size != preview["archive_size_bytes"]:
        raise RuntimeError("Export differs from preview")
    _check_files(db, identity, before, root, preview)
    print(json.dumps([before, preview["archive_digest"], preview["expected_branch_heads"], phases]))
PY
done
```

## Další pokusy podle priority

1. Změřit odděleně sémantické načtení právě aktivních událostí těsně před uzavřením a po něm se stejnou historií. U každé změřit fyzické načtení, obnovu objektů a audit úplných logů. Vždy porovnat všechny výsledky, seed, hlavy a seskupení logů.
2. Na vyhrazeném stroji opakovat exportní páry s měřením jednotlivých dokončení zápisu a čekání na úložiště. Ověřit i Windows a vliv častějšího zápisu menších hlaviček vedle těla.
3. Na více větvích profilovat podíl opakovaně ověřovaných společných revizí. Před případnou změnou doložit stejné odmítnutí poškozených i neúplných archivů. Ponechat všechna ověření povinná v Portable v1.

## Zápis při chybě média a vnořeném volání

Nezávislá kontrola na `671733afc` doložila dvě chyby. Po selhání zápisu se standardní `ZipFile.close` ještě pokouší zapsat adresář, čímž znovu zkopíroval celé nezapsané tělo. Původní výjimka prošla a chybný archiv nedostal otisk. V samostatném testu mohl umělý zapisovač se zpětným přístupem k soukromému oknu mezi dvěma zápisy změnit jeho obsah. V tomto případě už se mohl lišit otisk od skutečného výstupu. Běžnému souborovému zapisovači se takový přístup nepředává.

Oprava při chybě ponechá jen neplatné okno pro úklid ve stejné logické pozici. Další commit ani vystavení otisku nejsou možné. Při zápisu a flush nelze ze zpětného volání editovat okno ani je předčasně potvrdit. Zapisovač dostane pohled na záhlaví pouze pro čtení a velké tělo jako původní neměnné bajty.

| Velikost nezapsaného těla | Maximum sledovaných alokací během zápisu a úklidu před opravou | Po opravě |
|---|---:|---:|
| 1 MiB | 1 183 092 B | 3 697 B |
| 8 MiB | 9 440 413 B | 3 482 B |

Samostatná sonda spustila `tracemalloc.start()` po vytvoření těla, okna a cíle a před otevřením archivu. Pro soubor `blobs/` s 64 znaky za lomítkem vyvolá `BytesIO.write` záměrný `OSError` u těla. Zaznamená se `tracemalloc.get_traced_memory()[1]` po opuštění kontextu archivu. Měří se alokace Pythonu po startu sondy, bez vstupu a bez vlivu nativních alokací na RSS. [Regresní testy](../../tests/experiment_gen2/test_gen2_portable_member_window.py) ověřují velikost mezilehlého bufferu, výjimku a nepřítomnost otisku po chybě. Neobsahují časový limit ani závislost na konkrétním alokátoru.

### Opakování po ošetření chyb při zápisu

[Všech osm nových průchodů W61](../../tools/gen2_perf_lab/results/20261229/portable/zip-final-w61.json) v pořadí A B B A B A A B. A je původní engine, B obsahuje i opravu selhaného okna (`53f97abd8`). Stejný procesor 3, samostatné procesy pro Preview a Export. Jiné úlohy využívaly zbytek kvóty. Všech osm výsledků má při shodě celého Preview, uložené hlavy a skutečného výstupu totožný archiv 857 527 915 B s SHA-256 `709bcd50cae90f56e9609813b14df9f784320a8d52e7596402e236ba299adf6c`.

| W61, mediány | RSS A → B v KiB | Změna | Wall A → B v s | CPU A → B v s |
|---|---:|---:|---:|---:|
| Preview | 101 566 → 81 304 | −19,95 % | 24,00 → 22,91 | 23,12 → 22,23 |
| Export | 101 546 → 81 068 | −20,17 % | 25,90 → 27,43 | 24,21 → 26,36 |

Každý průchod B měl nižší RSS než kterýkoliv průchod A. V této sérii byl medián wall exportu o 5,92 % vyšší a CPU o 8,89 % vyšší. V jednom páru se doba exportu zhoršila o 47,45 %. Původní kratší série vyšla časově příznivěji. Rozhodnutí o paměti vychází z opakovaných špiček, pro čas exportu je třeba zohlednit i toto zhoršení.

### Opakování bez dalšího benchmarku na stroji

[Nezatížená série W61](../../tools/gen2_perf_lab/results/20261229/portable/zip-quiet-w61.json) opakuje výše uvedený postup pro CPU 3, profil `fast` a pořadí A B B A B A A B. Všechny časy měříme od zahájení příslušné operace až po její návrat. Pro každý náhled a zápis byl spuštěn nový proces. Dvojice checkoutů `2681efcf6` a `b5119e4af` má shodné stromy `src` s `a67574fa6` a `53f97abd8`. Kontrolní checkout `2681efcf6` je lokální. Z historie odeslané větve pro něj použijte `05547e4f1` se stejnými zdroji enginu i měřidlem Portable. Rozdíl ve skriptu `fax_window.py` není součástí tohoto měření. Ve všech osmi průchodech odpovídá zdroj, hlava, celý výsledek Preview a Exportu, velikost archivu i jeho úplný SHA-256 uvedený výše.

| Medián | RSS A → B v MiB | Wall A → B v s | CPU A → B v s | MiB/s A → B |
|---|---:|---:|---:|---:|
| Preview | 99,26 → 79,15 | 23,56 → 20,81 | 23,03 → 20,48 | 34,87 → 39,31 |
| Export | 99,35 → 79,23 | 23,18 → 22,28 | 22,90 → 22,10 | 35,28 → 36,72 |

Propustnost je medián čtyř podílů velikosti výsledného archivu a času operace. Náhled archiv fyzicky nevytváří. V této sérii čas i CPU klesly ve všech čtyřech dvojicích pro obě operace. Změny wall Exportu jsou −6,41 %, −5,64 %, −5,15 % a −1,37 %. Časová regrese z předchozí série se v klidnějších podmínkách nezopakovala. **Opakovatelným přínosem zůstává snížení špičky RSS přibližně o pětinu.** V obou posledních řadách je nejvyšší RSS každé z operací v B nižší než nejnižší hodnota v příslušném A. Závěr není odhadem špičky celé obnovy po přenosu.
