# Nezávislý architektonický audit Squash Enginu · 22. prosince 2026

**Stav: analýza a doporučení.** Dokument nemění kód, Master ani sportovní pravidla a nic neschvaluje. O produktu a o každém merge rozhoduje Radim. Autor: Claude v roli nezávislého oponenta.

Audit začal otázkou, jestli Generation II unese kariéru na desítky sezon, tisíce hráčů a stovky tisíc zápasů. Potom se rozšířil na celý repozitář.

- **Odkazy na kód** vedou na commit `84ddcd2d766e9634f12069e62759d7a99fd499e5`, vrchol [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371), na kterém se četlo i měřilo. Cesty jsou relativní k `src/beta_engine/`, pokud nezačínají jinou složkou repozitáře.
- **Pojmy.** *Uživatel* je člověk, který engine ovládá. *Hráč* je simulovaný sportovec. *Draft* jsou kroky kariéry, které ještě neprošly přes Save. *Slot* je skupina zápasů odehraná najednou. *Otisk* je kontrolní hash obsahu.

## Obsah

1. [Předání](#1-předání)
2. [Závěr](#2-závěr)
3. [Analyzované verze](#3-analyzované-verze)
4. [Rozsah ATP 2000–2026](#4-rozsah-atp-20002026)
5. [Zjištění podle priority](#5-zjištění-podle-priority)
6. [Odolnost proti selhání](#6-odolnost-proti-selhání)
7. [Dlouhodobá škálovatelnost](#7-dlouhodobá-škálovatelnost)
8. [Hodnocení architektury a kvality kódu](#8-hodnocení-architektury-a-kvality-kódu)
9. [Názory a architektonická oponentura](#9-názory-a-architektonická-oponentura)
10. [Co je velmi dobré a neměnit](#10-co-je-velmi-dobré-a-neměnit)
11. [Prioritizovaný plán](#11-prioritizovaný-plán)
12. [Měření, pokusy a testy](#12-měření-pokusy-a-testy)
13. [Vyvrácené domněnky](#13-vyvrácené-domněnky)
14. [Omezení auditu](#14-omezení-auditu)
15. [Přílohy](#15-přílohy)

## 1. Předání

Tento dokument stačí k převzetí všech výsledků auditu. Nic z nich zatím není začleněné do `buuk`.

| Co | Kde | Stav |
|---|---|---|
| Oprava nálezu 1 | [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385), větev `claude/gen2-refused-step-write` | Draft. Čeká na kontroly, na nezávislou revizi a na rozhodnutí o začlenění. |
| Audit a skripty k měřením | [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386): tento dokument a [složka se skripty](../diagnostics/independent_engine_audit_20261222), větev `claude/charming-euler-v3sy3z` | Draft, jen dokumentace |
| Nálezy 2 až 14 | [kapitola 5](#5-zjištění-podle-priority) | Audit na nich dál nepracuje, čekají na zadání |

**Co udělat první:**

1. Nechat Radima rozhodnout otázky 1 a 2 z [otevřených rozhodnutí](#otevřená-rozhodnutí-pro-vlastníka): schvalování turnajů ATP a práva k datům. Bez nich nejde dokončit data ATP.
2. Po začlenění [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) začlenit [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385) a [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256). Oprava na #2360 nezávisí, pořadí jen šetří jeho hotovou akceptaci.
3. Zadat úkoly 1, 2, 3 a 5 z [prioritizovaného plánu](#11-prioritizovaný-plán). Úkol 4 navazuje na #2360.

**Co audit záměrně nedělal.** Jiní ve stejné době pracovali na výkonu prvních sezon, Cold Reopen, Restore, paměti, integraci PR, meziplatformním determinismu a historických benchmarcích. Audit k nim dává jen [vzkazy a kritéria](#vzkazy-pro-běžící-práce). PR [#2381](https://github.com/Jasmetk0/squash-tour-beta/pull/2381), [#2382](https://github.com/Jasmetk0/squash-tour-beta/pull/2382), [#2383](https://github.com/Jasmetk0/squash-tour-beta/pull/2383) a [#2384](https://github.com/Jasmetk0/squash-tour-beta/pull/2384) vznikly souběžně a audit je nečetl.

## 2. Závěr

**Generation II dnes dlouhou kariéru spolehlivě neodehraje.** Úložiště by ji uneslo a přepis nedává smysl. Všechny nalezené problémy jdou opravit uvnitř současné architektury. Chybí hlavně toto:

- **Obnova hráčů.** Do kariéry Gen II nepřicházejí noví hráči a mladí se téměř nezlepšují. Po 26 sezonách zbude z 1 000 hráčů 215 a nejmladšímu je 41 let.
- **Přesnost po chybě zápisu.** Když databáze odmítne uložit krok, další Save může tiše zapsat špatné přihlášky hráčů. Chyba je i na `buuk`. Oprava je hotová v [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385) a čeká na začlenění.
- **Bezpečná aktualizace enginu.** Nová verze může tiše změnit neuložené výsledky, nebo zamknout celou kariéru.
- **ATP.** Vyřazovací turnaj ATP nejde odehrát v žádné generaci a Gen II neumí změnit pravidla žebříčku během kariéry.
- **Uživatelská cesta.** Celou sezonu FAX nejde spustit z Adminu.
- **Zelená regrese.** Plná sada testů neprošla od 14. června 2026.

Školní známkou: **jádro enginu 2, připravenost na pre-alphu 4**. Je to úsudek auditu, ne měření.

## 3. Analyzované verze

| Předmět | Přesný commit | Co s ním audit udělal |
|---|---|---|
| `buuk` | `fa4cd02dc5227768f75b3d12d3501a40ded30a68` | Výchozí stav z 15. prosince. Ověření nálezu 1 a padajících testů, základ opravy. |
| [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371) | `84ddcd2d766e9634f12069e62759d7a99fd499e5` | **Hlavní čtený a měřený kód**, vrchol navazujícího řetězce |
| [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) | `fb734d9d9186ad0b1545d212836a460d93d78c12` | Hlavní integrační kandidát. Kontrola nálezů 1 až 4 a zkušební sloučení s opravou. Ve 22:05 UTC na něm prošlo 129 kontrol a 4 se přeskočily. |
| [#2376](https://github.com/Jasmetk0/squash-tour-beta/pull/2376) | `6ca5d94fb000d971505af52fa342b045504bdb22` | Kontrola nálezů 1 až 4, zkušební sloučení |
| [#2377](https://github.com/Jasmetk0/squash-tour-beta/pull/2377) | `ec4ed634f4d9b43def42f51331ef85752fcc7f41`, později `1dd348fadf226776cd1826685041faa632421cc9` | Totéž |
| [#2378](https://github.com/Jasmetk0/squash-tour-beta/pull/2378) | `ddecf6bb72652836fbe75be7700aff5c129d207e`, později `68083d4d46d4bd0bd14d42dd91914cb23f92b24c` | Totéž |
| [#2379](https://github.com/Jasmetk0/squash-tour-beta/pull/2379) | `59e38944beaae45abb6e75c9e98b345cde90d3dd`, později `096ff315d1e0db778b90c59fa2a8a27f45a324fe` | Totéž. Nový test opravy běžel na kódu sloučeném s `3b32063d6440530cb4d9826ba92b8f78c43e9790`, poslední zkušební sloučení na `82bcd248f52b7dcde46c7b5bca2ae913e7a4d054`. |
| [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) | `a0f19c7eec16f34934017f5c7bae97e42838821e` | Text rozhodnutí o 27 sezonách ATP |
| [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) | `53814bb3d563da2810004f0cb7cf44eaca27f28e` | Podklady k ATP |
| [#2380](https://github.com/Jasmetk0/squash-tour-beta/pull/2380) | `53c22d594cda6c68259ff91fcd66c09be457b6c2` | Plán integrace |
| Vytrvalostní měření z 21. prosince | `e72b5657ddf4b031ec279d2d1cba632cf2a3e71e` | Převzatá čísla, audit měření neopakoval |
| Oprava nálezu 1, [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385) | `6346d3242a4f7af5b3d89a2c59fc70cc7eb8124a` | Commit s opravou, přímo nad `buuk`. Další commit v PR mění jen test. |

Nálezy 1 až 4 jsou ve všech uvedených kandidátech.

Měření běžela v linuxovém kontejneru se 4 vCPU, 15 GiB RAM a Pythonem 3.13. Padající testy a testy opravy běžely v Pythonu 3.11, který používá CI. Časy z kontejneru neodpovídají referenčnímu PC s Windows.

## 4. Rozsah ATP 2000–2026

Zadavatel auditu 22. prosince potvrdil, že první pre-alpha má obsahovat všech 27 sezon ATP. Odpovídá to [rozhodnutí vlastníka z 16. prosince](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7787556011). Dvě sousední sezony s osmi Grand Slamy jsou podle něj průběžný mezikrok.

Text tohoto rozhodnutí je zatím jen v draftu [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256). Kandidáti [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360), [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371) a [#2379](https://github.com/Jasmetk0/squash-tour-beta/pull/2379) mají v Masteru starší rozsah dvou sezon. Zkušební sloučení #2256 s nimi skončilo jediným konfliktem, v `CURRENT_STATE.md`.

### Co 27 sezonám brání

| Překážka | Důkaz |
|---|---|
| Vyřazovací turnaj ATP nejde odehrát ani v Gen I | Kód ho výslovně odmítá: [`application/atp_sourced_edition.py:77-100`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/atp_sourced_edition.py#L77-L100) |
| Squashový profil má 23 z asi 1 743 turnajů (19 vyřazovacích, 4 skupinové) | [`config/reference_packages/atp_tour_1990_2026/squash_sporting_profiles_v1.json`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/config/reference_packages/atp_tour_1990_2026/squash_sporting_profiles_v1.json) |
| Pravidla žebříčku se v kariéře Gen II nezmění | Příkaz `policy` je zakázaný ([`experiment_gen2/runtime_l2.py:922-923`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l2.py#L922-L923)) a kontrola vyžaduje stejná pravidla jako při založení ([`domain/tournaments/calendar_native_tour.py:29`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/tournaments/calendar_native_tour.py#L29)). Kariéra s plánem na 25 sezon měla jediné pravidlo, 15 nejlepších výsledků. |
| Nulu za vynechaný povinný turnaj Gen II nepodporuje | [`experiment_gen2/runtime_l5.py:925-926`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L925-L926) |
| Další sezonu s automatickými přihláškami nejde do uložené kariéry přidat | [`experiment_gen2/native_fax_v03_season.py:352`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L352). Jinou cestu audit nenašel. |
| Dojdou hráči | Na začátku 27. sezony jich zbývá 215, týden s Grand Slamem jich potřebuje 240 (128 v hlavní soutěži a 128 v kvalifikaci, z níž 16 postoupí) |
| Každý turnaj schvaluje Radim zvlášť | [`docs/ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md:5`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/docs/ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md?plain=1#L5) |
| Práva k historickým datům nejsou vyřešená | [`docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md). Repozitář je veřejný. |

**Stav podkladů podle [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258):** výzkumný profil existuje pro 1 742 z 1 743 turnajů, uzavřených je 584. Pravidla sezon jsou doložená pro 19 z 27 let, pro jeden rok částečně a pro sedm chybí. Audit tato čísla převzal a neověřoval je.

[#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) u ATP rozlišuje osm období pravidel. Sdílená služba změnu pravidel do budoucna umí ([`application/calendar_tour_service.py:1679-1700`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/calendar_tour_service.py#L1679-L1700)), Gen II ji zatím jen nepouští.

### Odhad velikosti

Přepočet z formátů sezon 2024–2025, z první sezony FAX v [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) a z vytrvalostního měření 21. prosince. Není to změřená kariéra ATP. Výpočet je v [`atp_scope.py`](../diagnostics/independent_engine_audit_20261222/atp_scope.py).

| Položka | Odhad pro 27 sezon |
|---|---|
| Zápasy | asi 110 tisíc (4 060 v roce 2024, 3 951 v roce 2025) |
| Databáze | asi 20 GiB, z toho 12 GiB zápasy |
| Jeden souvislý běh | 13 hodin při stálém tempu, 49 hodin při dosud změřeném zpomalování |
| Otevření na konci | asi 1 hodina při dosavadním tempu růstu |
| Restore na konci | asi 2 hodiny při dosavadním tempu růstu |

Limit jedné úlohy na GitHubu je 6 hodin. Akceptační běh proto musí jít rozdělit na sezony a navázat na uložený stav.

### Doporučení k ATP

1. Postavit **jednu společnou cestu** z balíčku do kariéry pro FAX i ATP, ne druhý program jen pro ATP.
2. Umožnit **přidání další sezony** a **plán budoucích pravidel** jako běžný krok kariéry. Bez toho musí být všech 27 sezon hotových už při založení.
3. **Schvalovat po šablonách.** Podle [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) má všech 127 turnajů sezon 2024–2025 dohromady deset tvarů. Radim by schválil šablonu a k ní seznam turnajů, zvlášť jen odchylky. Mění to jeho pravidlo z 27. listopadu, takže to musí potvrdit on.
4. Začít sezonami 2024 a 2025, které mají nejlépe zpracované podklady, a pak přidávat starší období pravidel.

## 5. Zjištění podle priority

Pravděpodobnost říká, jestli problém nastane při běžném používání. „Reprodukováno“ znamená, že ho audit sám vyvolal.

| # | Zjištění | Pravděpodobnost | Závažnost | Složitost opravy | Jistota |
|---|---|---|---|---|---|
| 1 | [Po odmítnutém zápisu se uloží špatné přihlášky](#nález-1-po-odmítnutém-zápisu-se-uloží-špatné-přihlášky) | nízká | kritická | malá, hotovo v [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385) | vysoká, reprodukováno i s opravou |
| 2 | [Kariéra nedostává nové hráče](#nález-2-kariéra-nedostává-nové-hráče) | jistá | kritická | střední | vysoká |
| 3 | [Aktualizace enginu tiše mění neuložené výsledky](#nález-3-aktualizace-enginu-tiše-mění-neuložené-výsledky) | střední | kritická | malá | vysoká, reprodukováno |
| 4 | [Odmítnutý draft zamkne kariéru](#nález-4-odmítnutý-draft-zamkne-kariéru) | střední | kritická | malá | vysoká, reprodukováno |
| 5 | [Plná regrese neprošla od června](#nález-5-plná-regrese-neprošla-od-června) | jistá | kritická | střední | vysoká |
| 6 | [Pre-alpha nemá v Gen II uživatelskou cestu](#nález-6-pre-alpha-nemá-v-gen-ii-uživatelskou-cestu) | jistá | kritická | velká | vysoká |
| 7 | [ATP nejde odehrát](#nález-7-atp-nejde-odehrát) | jistá | kritická | velká | vysoká |
| 8 | [Hráči se vyvíjejí asi 50× pomaleji](#nález-8-hráči-se-vyvíjejí-asi-50-pomaleji) | jistá | vysoká | střední | vysoká |
| 9 | [Revize neznají verzi enginu](#nález-9-revize-neznají-verzi-enginu) | jistá při změně pravidel | vysoká | střední | vysoká |
| 10 | [Otevření a Restore rostou rychleji než historie](#nález-10-otevření-a-restore-rostou-rychleji-než-historie) | jistá | vysoká | velká | vysoká, čísla ze staršího commitu |
| 11 | [Balíček pro Windows neumí Gen II](#nález-11-balíček-pro-windows-neumí-gen-ii) | jistá | vysoká | střední | vysoká, u knihovny střední |
| 12 | [Logy zápasů tvoří většinu databáze](#nález-12-logy-zápasů-tvoří-většinu-databáze) | jistá | vysoká | střední | střední, 4 zápasy |
| 13 | [Chyby úložiště jsou nesrozumitelné](#nález-13-chyby-úložiště-jsou-nesrozumitelné) | střední | střední | malá | vysoká |
| 14 | [Gen II za běhu přepisuje funkce Gen I](#nález-14-gen-ii-za-běhu-přepisuje-funkce-gen-i) | jistá | střední | velká | vysoká |

### Nález 1: Po odmítnutém zápisu se uloží špatné přihlášky

**Důkaz.** Runtime si změněnou část kariéry zapamatuje jako „už viděnou“ dřív, než se krok uloží ([`experiment_gen2/runtime_l5.py:1502-1508`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L1502-L1508)). Když zápis žurnálu selže, zůstanou navíc řádky odmítnutého kroku v paměťové kopii databáze ([`experiment_gen2/runtime_l2.py:1133-1136`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l2.py#L1133-L1136)). Stejný kód je na `buuk` i ve všech kontrolovaných kandidátech.

Pokus přes skutečný HTTP server: jiné spojení drží zámek databáze, zatímco uživatel přihlašuje čtyři hráče do turnaje.

| Co uživatel udělá po chybě 500 | Uložené přihlášky | Úplný audit |
|---|---|---|
| Bez chyby (kontrola) | 4 ze 4 | projde |
| Zopakuje stejný příkaz | 0 ze 4 | selže |
| Přihlásí čtyři jiné hráče | 8 místo 4 | selže |

Stejně dopadnou záznamy o vstupu hráčů na Tour. Save se v obou případech tváří úspěšně, ale úplným auditem kariéra od té chvíle neprojde.

Chyba se týká jen kroků, které mění ruční přihlášky nebo vstupy na Tour. Běžné týdny a automatické přihlášky FAX tam žádné řádky nemají, takže se v nich nic neztratí. Výjimkou je první týden nové kariéry: také v něm se nic neztratí, ale kariéra přesto neprojde auditem, protože v revizi chybí dva prázdné záznamy.

**Dopad.** Uživatel nic nepozná. Uložená kariéra má vnitřní rozpor a přihlášky v ní chybí nebo přebývají.

**Řešení.** Hotová oprava je v [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385), commit [`6346d3242`](https://github.com/Jasmetk0/squash-tour-beta/commit/6346d3242a4f7af5b3d89a2c59fc70cc7eb8124a), založená přímo na `buuk`. Runtime si změněné řádky zapamatuje až ve chvíli, kdy je krok v žurnálu, a při chybě vrátí paměťovou kopii databáze do předchozího stavu. Formát uložených dat ani sportovní výsledky se nemění.

Ověření:

- V turnaji se odmítlo všech 14 kroků a uložené revize vyšly stejně jako bez rušení. Bez opravy se rozejdou u přihlášek.
- V automatické kariéře přes dvě sezony na kódu [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371) se odmítlo všech 116 kroků, včetně přihlášek, losů a dvou Finals. Poslední revize je opět stejná.
- Všech 49 stávajících testů Gen II z `buuk` prošlo, včetně testů s C++ zapisovačem.
- Do [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360), [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371), [#2376](https://github.com/Jasmetk0/squash-tour-beta/pull/2376), [#2377](https://github.com/Jasmetk0/squash-tour-beta/pull/2377), [#2378](https://github.com/Jasmetk0/squash-tour-beta/pull/2378), [#2379](https://github.com/Jasmetk0/squash-tour-beta/pull/2379) a [#2381](https://github.com/Jasmetk0/squash-tour-beta/pull/2381) jde oprava začlenit bez konfliktu. Na sloučeném kódu #2360 a #2379 prošel nový test, na #2371 dalších 55 testů úložiště a obnovy.

Oprava nespraví kariéru, která se poškodila už dřív. Dokud není začleněná, pomůže po chybě zápisu aplikaci restartovat a krok zadat znovu.

**Test.** Regresní test `tests/api/test_gen2_refused_step_write.py` je součástí opravy a patří do povinného výběru kontrol PR. Skript [`failed_step_write.py`](../diagnostics/independent_engine_audit_20261222/failed_step_write.py) ukazuje chybu přes HTTP Admin na neopraveném kódu; `--with-fix` v něm zkouší první návrh opravy.

### Nález 2: Kariéra nedostává nové hráče

**Důkaz.** Narození hráčů se připraví, jen když kariéra už obsahuje uložené prospekty ([`application/calendar_tour_service.py:1268-1316`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/calendar_tour_service.py#L1268-L1316)). Gen II je nikde nevytváří a jejich absenci nehlásí. Ročníky nových hráčů umí jen služba Gen I ([`application/native_calendar_cohort_service.py:150-154`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/native_calendar_cohort_service.py#L150-L154)). Projekt mezeru zná, `CURRENT_STATE.md` ji vede jako „native prospect intake“, ale nikde není vidět její dopad na délku kariéry.

| Po sezonách | Aktivních z 1 000 | Nejmladší | Průměrný věk | S výchozím přítokem Gen I |
|---:|---:|---:|---:|---:|
| 0 | 1 000 | 15 | 25,0 | 1 000 |
| 5 | 963 | 20 | 29,3 | 1 993 |
| 10 | 934 | 25 | 33,8 | 3 074 |
| 15 | 821 | 30 | 37,6 | 4 157 |
| 20 | 591 | 35 | 40,3 | 5 215 |
| 25 | 295 | 40 | 43,0 | 6 307 |
| 26 | 215 | 41 | 43,2 | 6 517 |

Je to výpočet z věku vygenerovaných hráčů a automatického konce ve 46 letech ([`population_projection.py`](../diagnostics/independent_engine_audit_20261222/population_projection.py)). Dobrovolný konec kariéry v kódu není.

**Dopad.** Žádné nové hvězdy, stárnoucí žebříček a nakonec neobsazené turnaje. V plánu FAX je po 25 sezonách 12 týdnů, kdy je míst víc než všech aktivních hráčů (nejvíc 384).

**Řešení.** Napojit roční příchod hráčů na přechod sezony a chybějící zdroj hlásit jako blokaci. Zároveň doplnit dobrovolný konec kariéry a znovu nastavit velikost ročníku. Pro stálých 1 000 aktivních hráčů s kariérou dlouhou 15–20 let stačí asi 50–67 nových ročně, výchozích 200 by ji bez dobrovolného konce za 25 sezon zvětšilo na šestinásobek.

**Test.** Rychlý běh 25 a 27 sezon jen s populací, bez zápasů. Kontrolovat počet aktivních, věkové složení a obsazená místa v každém týdnu.

### Nález 3: Aktualizace enginu tiše mění neuložené výsledky

**Důkaz.** Žurnál Gen II ukládá jen názvy změněných částí ([`experiment_gen2/runtime_l5.py:1778-1780`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L1778-L1780)) a obnova po restartu výsledek s ničím neporovná ([`experiment_gen2/runtime_l5.py:1804-1830`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L1804-L1830)). Starší vrstva otisky ukládala i kontrolovala ([`experiment_gen2/runtime_l2.py:1482-1484`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l2.py#L1482-L1484)).

Pokus: server zabitý s jedním neuloženým slotem se spustil znovu s jednou změněnou konstantou zápasu. Obnova ohlásila `verified_working_draft`, otisk turnaje byl jiný a Save prošel. Obecně projde každá změna posledního neuloženého kroku.

**Dopad.** Uživatel po aktualizaci uloží jiné výsledky, než viděl.

**Řešení.** Ukládat do žurnálu otisk výsledku každého kroku a při obnově ho porovnat.

**Test.** `recovery_after_engine_change.py 1` musí skončit odmítnutím, `1 --same` přijetím ([`recovery_after_engine_change.py`](../diagnostics/independent_engine_audit_20261222/recovery_after_engine_change.py)).

### Nález 4: Odmítnutý draft zamkne kariéru

**Důkaz.** Se dvěma neuloženými sloty změněný engine draft odmítne, protože druhý krok čeká jiný otisk. Pak vrací 409 každá turnajová cesta: přehled, seznam uložených revizí, žebříček, náhled, Save i Restore ([`api/gen2_managed_admin.py:437-439`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/api/gen2_managed_admin.py#L437-L439)). Zahození draftu v aplikaci neexistuje.

Master přitom rozhodl, že draft jde obnovit, prohlédnout jen pro čtení, nebo vědomě zahodit ([`SQUASH_ENGINE_MASTER_VISION.md:1469-1473`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/SQUASH_ENGINE_MASTER_VISION.md?plain=1#L1469-L1473)).

**Dopad.** Uživatel se po aktualizaci nedostane ani k dříve uloženým sezonám.

**Řešení.** Přidat náhled jen pro čtení a zahození draftu. Uložené revize musí zůstat čitelné vždy.

**Test.** `recovery_after_engine_change.py 2`, potom zahození a porovnání kariéry s posledním Save.

### Nález 5: Plná regrese neprošla od června

**Důkaz.**

- Plná sada se spouští jen ručně ([`.github/workflows/full-test-suite.yml`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/.github/workflows/full-test-suite.yml)). Poslední úspěch je ze 14. června 2026, kdy ještě běžela podle rozvrhu.
- Poslední pokus 4. prosince ukončil po šesti hodinách limit GitHubu.
- Z 10 644 backendových testů jich kontroly PR 3 995 nevybírají, dokud se nezmění jejich soubor.
- Audit jich z této skupiny spustil přes 1 450. Třináct selhává kvůli kódu nebo zastaralému testu, jedenáct z nich i na `buuk` v Pythonu 3.11. Seznam je v [příloze A](#a-testy-které-padají-a-kontroly-pr-je-nespouštějí). Dalších 21 selhání způsobilo podle hlášek prostředí auditu.
- `buuk` nemá žádnou povinnou kontrolu.

**Dopad.** Chyba v ukládání nebo žebříčku může projít bez povšimnutí.

**Řešení.** Rozdělit sadu na nezávislé části pod jednu hodinu, spouštět ji každou noc, opravit třináct testů a zavést povinnou kontrolu na `buuk`.

**Test.** Dočasně vložit chybu do nevybírané skupiny. Brána musí zčervenat.

### Nález 6: Pre-alpha nemá v Gen II uživatelskou cestu

**Důkaz.** Admin nabízí prázdnou kariéru a malé testovací profily ([`experiment_gen2/managed_profiles.py:239`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/managed_profiles.py#L239)). Celá sezona FAX běží jen z měřicích skriptů. Svůj plán čte ze složky testů ([`experiment_gen2/native_fax_v03_season.py:114-116`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L114-L116)), kterou balíček pro Windows vynechává ([`tools/desktop/preview.spec:12`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tools/desktop/preview.spec#L12)). Plán má 76 turnajů, Master počítá s 80.

**Dopad.** Uživatel v Gen II nespustí jedinou plnohodnotnou sezonu.

**Řešení.** Přesunout plán FAX do verzovaného balíčku v `config`, nabídnout v Adminu profil v plném měřítku a rozdíl 76 a 80 turnajů nechat rozhodnout Radima.

**Test.** V prohlížeči nad zabaleným buildem: nová kariéra, celá sezona, Save, restart, přechod do další sezony.

### Nález 7: ATP nejde odehrát

Důkazy i doporučení jsou v [kapitole 4](#4-rozsah-atp-20002026).

**Dopad.** Pre-alpha s ATP je dnes nesplnitelná bez ohledu na výkon.

**Test.** Sezony 2024 a 2025 s osmi Grand Slamy, Save, restart a otevření třetí sezony. Teprve potom všech 27.

### Nález 8: Hráči se vyvíjejí asi 50× pomaleji

**Důkaz.** Roční změna je 0,11 bodu ze 200 ([`domain/players/calendar_sporting_week.py:31`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/players/calendar_sporting_week.py#L31)). Produkční funkce přidala patnáctiletým a šestnáctiletým za 10 sezon v průměru 1,0 bodu ([`development_rate.py`](../diagnostics/independent_engine_audit_20261222/development_rate.py)). Startovní svět přitom vypadá takto:

| Věk | Hráčů | Medián OVR | Medián potenciálu |
|---|---:|---:|---:|
| 15–17 | 107 | 83 | 149 |
| 18–20 | 188 | 103 | 152 |
| 21–23 | 190 | 122,5 | 149 |
| 24–26 | 131 | 134 | 149 |
| 27–29 | 140 | 151,5 | 153 |
| 30–34 | 167 | 146 | 156 |
| 35–45 | 77 | 111 | 149 |

Startovní svět tedy předpokládá asi 68 bodů růstu za 12 let, engine za tu dobu přidá asi 1,3 bodu.

**Dopad.** Talenty nikdy nedorostou. I po napojení nových hráčů by špičku tvořili jen ti původní.

**Řešení.** Nová verze vývojové politiky nastavená podle věkové křivky startovního světa. Hodnoty jsou v kódu označené jako prozatímní a schvaluje je Radim.

**Test.** Hráči narození v kariéře mají ve 27–29 letech podobné rozložení OVR jako stejný věk na startu.

### Nález 9: Revize neznají verzi enginu

**Důkaz.** Hlavička uložené revize verzi enginu ani pravidel neobsahuje ([`experiment_gen2/runtime_l5.py:1893-1904`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L1893-L1904)). Otevřít jde jediný formát úložiště a cesta k povýšení neexistuje ([`experiment_gen2/l5store.py:175-181`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/l5store.py#L175-L181)). Ručně psaná verze zápasového enginu má tři různé hodnoty: v9 ([`application/season_match_service.py:55`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/season_match_service.py#L55)), v10 ([`application/match_test_lab_service.py:37`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/match_test_lab_service.py#L37)) a v11 ([`application/authoritative_slot_matches.py:96`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/authoritative_slot_matches.py#L96)).

Verze se sice ukládá do vstupů zápasu ([`domain/matches/inputs.py:39`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/matches/inputs.py#L39)), ale audit nenašel místo, které by podle ní rozhodovalo o otevření kariéry.

**Dopad.** Aplikace nerozliší starší verzi od poškozených dat. Po změně sportovních výpočtů nebude jasné, jestli stará kariéra smí pokračovat.

**Řešení.** Do každé revize zapsat otisk enginu, pravidel a kalibrací. Povýšení udělat jako vědomý a zaznamenaný krok kariéry.

**Test.** Kariéra z předchozí verze se otevře pro čtení a nabídne povýšení, ne chybu.

### Nález 10: Otevření a Restore rostou rychleji než historie

**Důkaz.** Každé otevření znovu sportovně ověřuje celou historii ([`experiment_gen2/native_creation.py:448`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_creation.py#L448), [`experiment_gen2/native_qmain.py:652`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_qmain.py#L652)). Každá čtveřice archivovaných Finals navíc prochází všechna potvrzení a přechody ([`experiment_gen2/native_entry_portfolio.py:1319-1330`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L1319-L1330), [`experiment_gen2/native_finals_admission.py:87-115`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_finals_admission.py#L87-L115)), takže práce roste kvadraticky. Vytrvalostní měření z 21. prosince ukazuje mezi 1. a 2. sezonou otevření ze 317 na 752 s a Restore ze 121 na 821 s. Každá publikace žebříčku navíc znovu hashuje všechny výsledky od začátku kariéry ([`experiment_gen2/runtime_l5.py:918-940`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L918-L940)).

**Dopad.** Minuty a později hodiny čekání při každém spuštění.

**Řešení.** Ukládat ověřený bod: „historie je sportovně ověřená do revize X enginem s otiskem Y“. Při otevření kontrolovat hash celé historie a sportovně jen přírůstek. Úplnou kontrolu nechat jako samostatný audit. Na otevření a Restore už pracují jiní, proto jen toto kritérium: měřit po třech sezonách, ne po jedné.

**Test.** Čas otevření a Restore po 1., 2. a 3. sezoně téže kariéry.

### Nález 11: Balíček pro Windows neumí Gen II

**Důkaz.** Launcher spouští Gen I ([`tools/desktop/launcher.py:256`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tools/desktop/launcher.py#L256)) a zálohuje jen jeho databázi. Také export a import větve kariéry má jen Gen I ([`web/src/components/SavedBranchArchiveExportPanel.tsx`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/web/src/components/SavedBranchArchiveExportPanel.tsx), [`web/src/pages/SavedBranchArchiveImportPage.tsx`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/web/src/pages/SavedBranchArchiveImportPage.tsx)). Výchozí režim aplikace je také Gen I ([`main.py:124`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/main.py#L124)). Gen II navíc hledá `libcrypto-3.dll` jen ve složce běžné instalace Pythonu ([`experiment_gen2/l5hash.py:40-49`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/l5hash.py#L40-L49)). V zabalené aplikaci ji nejspíš nenajde a kariéra se neotevře. Na Windows to ověřené není. Kariéra také ukládá vnitřní stav knihovny OpenSSL, což je zastaralé rozhraní.

**Dopad.** V distribuované verzi uživatel Gen II nespustí ani nezálohuje.

**Řešení.** Režim Gen II v launcheru, záloha a export kariéry, vlastní přenositelný stav SHA-256.

**Test.** Čisté Windows bez Pythonu: vytvořit, uložit, restartovat, zálohovat, obnovit.

### Nález 12: Logy zápasů tvoří většinu databáze

**Důkaz.** Zápas má po kompresi 111 až 122 kB, samotný výsledek bez logů asi 330 B ([`match_log_size.py`](../diagnostics/independent_engine_audit_20261222/match_log_size.py), dva sloty po dvou zápasech). Při 5 258 zápasech za sezonu jde asi o 60 % přírůstku databáze. Zmenšení historie existuje ([`experiment_gen2/l5store.py:268`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/l5store.py#L268)), aplikace ho ale nevolá.

**Dopad.** Desítky GiB na kariéru a pomalé zálohy.

**Řešení.** Držet logy v samostatném souboru a v kariéře jen výsledek s otiskem logu. Komprese zstd na stupni 19 by na vzorku ušetřila 38 %, stála by asi 0,4 s na zápas. O mazání logů musí rozhodnout Radim, Master je potřebuje pro Replay.

**Test.** Oddělení logů nezmění žádný otisk revize, žebříček ani historii hráče.

### Nález 13: Chyby úložiště jsou nesrozumitelné

**Důkaz.** Webová vrstva Gen II při zápisu nezachytává `sqlite3.OperationalError`. Hotová kontrola volného místa ([`experiment_gen2/l5_storage_health.py:228-240`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/l5_storage_health.py#L228-L240)) slouží jen samostatnému nástroji `storage_check`. Když selže samotný `COMMIT`, může navíc následné `ROLLBACK` zakrýt původní příčinu ([`experiment_gen2/runtime_l5.py:1798-1801`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L1798-L1801)); to audit jen vyčetl z kódu.

**Dopad.** Při plném disku nebo zamčené databázi uživatel uvidí obecnou chybu 500. Spolu s nálezem 1 ho to vede přímo k opakování, které kariéru poškodí.

**Řešení.** Kontrola volného místa před týdnem a před Save, srozumitelné hlášky.

**Test.** Vložit chybu do každého zápisu turnajové kariéry a výsledek porovnat s kontrolním během. Vhodný základ je `tests/support/fault_kit.py`.

### Nález 14: Gen II za běhu přepisuje funkce Gen I

**Důkaz.** Během jednoho týdne Gen II nahradí 31 produkčních funkcí a vlastností přes `unittest.mock.patch` ([`experiment_gen2/runtime_l5.py:812-912`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L812-L912)). Týden načte 391 modulů a 143 597 řádků, z toho vlastních 19 175 ([`gen1_dependency.py`](../diagnostics/independent_engine_audit_20261222/gen1_dependency.py)).

**Dopad.** Přejmenování nebo změna funkce v Gen I může potichu změnit chování Gen II.

**Řešení.** Nahradit přepisování předaným rozhraním. Potom vyřadit asi 71 tisíc řádků, které Gen II staticky nepotřebuje.

**Test.** Týden bez jediného přepsání dá stejný otisk.

### Menší nálezy

- **Web nemá Error Boundary.** Chyba v jedné komponentě shodí celý Admin. Hlavní balík má 3,0 MB (745 kB po kompresi) a nenačítá se po částech.
- **CI nespouští linter ani typovou kontrolu Pythonu.** Samotný `ruff` hlásí mimo jiné 73 nepoužitých importů, 14 výjimek bez uvedení původní příčiny a 6 funkcí, které zachytávají proměnnou cyklu.
- **Příkaz `beta-engine` spouští server s automatickým restartem** při změně souboru ([`cli.py:8`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/cli.py#L8)). Pro vývoj je to v pořádku, pro uživatele ne.
- **Databáze Gen I nemá verzi schématu.** Starší aplikace otevře novější databázi bez varování ([`infrastructure/db/repositories.py:1934-1942`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/db/repositories.py#L1934-L1942)).
- **API Gen I nekontroluje Host ani Origin.** Gen II ano ([`api/gen2_managed_admin.py:95-110`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/api/gen2_managed_admin.py#L95-L110)).
- **V `config` je 173 z 353 MiB přesných kopií**, hlavně země zkopírované do balíčků `fifa_earth` a `atp_earth`.
- **Vedle sebe žijí tři výpočty žebříčku** (`rankings/engine.py`, `official.py`, `calendar_official.py`) **a dvě losování** (`draws/engine.py`, `tournaments/draw_authority.py`).
- **Zdraví nemá v Gen II číselný vliv** ([`domain/players/sporting.py:296`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/players/sporting.py#L296)), přestože Master chce trvalé následky zranění už v pre-alphě.
- **Odhad síly hráče se zaokrouhluje na 12 desetinných míst** ([`domain/players/turn_pro_perception.py:214`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/players/turn_pro_perception.py#L214)), ostatní výpočty na 4–8. Je to jediné nalezené místo, kde by se mohly rozejít platformy.

## 6. Odolnost proti selhání

| Scénář | Stav | Důkaz | Co chybí |
|---|---|---|---|
| Pád během zápasu nebo týdne | bezpečné, testované | Krok se zapíše do žurnálu dřív, než se změní stav. Nedokončený slot se přehraje se stejným seedem. Testy proces skutečně zabíjejí ([`tests/api/test_gen2_managed_recovery.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tests/api/test_gen2_managed_recovery.py), [`tests/experiment_gen2/test_gen2_l5_resilience.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tests/experiment_gen2/test_gen2_l5_resilience.py)). | Master počítá s potvrzením po každé výměně ([`SQUASH_ENGINE_MASTER_VISION.md:3245`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/SQUASH_ENGINE_MASTER_VISION.md?plain=1#L3245)), Gen II potvrzuje celý slot. Při pádu se ztratí jen čas. |
| Pád během Save, přerušený zápis do databáze | bezpečné, testované | Jedna transakce, WAL, `synchronous=FULL`, hlava větve se posune jen z očekávané revize | Test výpadku napájení na Windows. Synchronizace složky se tam vynechává ([`experiment_gen2/managed_registry.py:173-176`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/managed_registry.py#L173-L176)). |
| Plný disk při Save | bezpečné, testované u ruční kariéry | [`tests/api/test_gen2_managed_recovery.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tests/api/test_gen2_managed_recovery.py) | Stejný test pro turnajovou kariéru |
| Odmítnutý zápis kroku | **chybné** | [Nález 1](#nález-1-po-odmítnutém-zápisu-se-uloží-špatné-přihlášky) | Začlenit hotovou opravu s regresním testem |
| Nedostatek RAM | pro soubor stejné jako pád, operaci ale nejde dokončit | Špička 8 063 a 8 645 MiB po 1. a 2. sezoně na starším commitu, referenční PC má 8 GB. [#2379](https://github.com/Jasmetk0/squash-tour-beta/pull/2379) uvádí po opravě 5,1 místo 12,6 GiB po Restore. | Test se skutečným nedostatkem paměti |
| Opakované odeslání příkazu | bezpečné, testované | Stejné ID vrátí původní potvrzení, jiný obsah pod stejným ID se odmítne ([`experiment_gen2/runtime_l2.py:1090-1094`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l2.py#L1090-L1094)) | – |
| Souběžné požadavky z Adminu | bezpečné, testované | Jeden zámek a kontrola přesné pozice kariéry | Dlouhá operace zastaví celý server, protože běží přímo v jeho smyčce |
| Restart po neúspěšné operaci | bezpečné jen se stejnou verzí enginu | [Nálezy 3](#nález-3-aktualizace-enginu-tiše-mění-neuložené-výsledky) [a 4](#nález-4-odmítnutý-draft-zamkne-kariéru) | Verze enginu v žurnálu a zahození draftu |
| Částečná revize, poškozený checkpoint | bezpečně odmítnuto, testované | Obsah se ověřuje hashem ([`tests/experiment_gen2/test_gen2_l5_corruption_matrix.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tests/experiment_gen2/test_gen2_l5_corruption_matrix.py)) | Cesta k nápravě. Aplikace neumí kariéru Gen II zálohovat ani exportovat. |

## 7. Dlouhodobá škálovatelnost

Údaje označené „repozitář“ jsou z `docs/testing/GEN2_OVERNIGHT_ENDURANCE_20261221.md` (commit `e72b5657`, 1 040 hráčů, 76 turnajů a 5 258 zápasů za sezonu).

| Oblast | Jak se vyvíjí | Podklad |
|---|---|---|
| Velikost databáze | Asi 23 GiB po 25 a 47 GiB po 50 sezonách FAX | Repozitář: 854 MiB po 1. a 1 812 MiB po 2. sezoně. Zbytek je lineární extrapolace. |
| Počet uložených revizí | Není limit | Kontrola řetězu trvá 0,035–0,040 ms na revizi. Při 567 revizích za sezonu je to asi 0,5 s po 25 sezonách. |
| Paměť | Roste s historií | Uzavřené výsledky ([`experiment_gen2/runtime_l5.py:918-940`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L918-L940)) a údaje o všech minulých turnajích ([`experiment_gen2/native_entry_portfolio.py:1154`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L1154)) zůstávají v RAM |
| Validace historie, otevření, Restore | Rostou rychleji než historie | [Nález 10](#nález-10-otevření-a-restore-rostou-rychleji-než-historie). Na [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) je po jedné sezoně otevření 95 s a Restore 46 s, druhá sezona rozhodne. |
| Zápis | Krok má stálý čas | Vlastní měření: 0,18–0,22 s na týden a Save u 200 hráčů, stejně na začátku i po 350 revizích |
| Serializace | Hlavní skrytá cena | Repozitář: 71,6 GB převedených na text, aby se uložilo asi 1,8 GB |
| Stav hráčů | 1,4–1,5 kB na hráče a týden | Při 1 000 hráčích asi 90 MB za sezonu, při 6 300 hráčích asi 0,55 GB |
| Dlouhý plán dopředu | Není limit | Prázdný týden trval 1,0–1,5 s při plánu na 2, 10 i 25 sezon. Otevření se prodloužilo z 1,5 na 4–5 s. |
| Obnova po pádu | Otevření plus přehrání neuložených kroků | Zdědí růst otevření |
| Aktualizace enginu | Není řešená | [Nález 9](#nález-9-revize-neznají-verzi-enginu) |

**Dnešní benchmarky pozdní kariéru nepopisují.** Bez doplňování bude hráčů méně, s výchozím doplňováním asi 6 000. Výkon i paměť proto stojí za to měřit s oběma populacemi.

## 8. Hodnocení architektury a kvality kódu

Celkově: **jádro enginu 2, připravenost na pre-alphu 4**. Známky jsou jako ve škole, 1 je nejlepší, a jde o úsudek auditu.

| Oblast | Funkčnost | Kvalita | Výkon | Udržovatelnost | Testy | Pre-alpha |
|---|---|---|---|---|---|---|
| Simulační engine a C++ | 2 | 2 | 2 | 3 | 1 | 2 |
| Pravidla, turnaje, žebříčky, vývoj hráčů | 4 | 2 | 3 | 3 | 2 | 4 |
| Databáze, ukládání, historie | 3 | 2 | 3 | 3 | 2 | 3 |
| Backend, API, Admin, frontend | 3 | 2 | 3 | 3 | 2 | 4 |
| Šablony a balíčky | 3 | 2 | 2 | 3 | 2 | 4 |
| Testy a GitHub Actions | 3 | 2 | 4 | 4 | 3 | 4 |
| Závislosti na Generation I | 3 | 3 | – | 4 | 3 | 3 |
| Kvalita kódu a technický dluh | – | 3 | – | 4 | 2 | 3 |

### Simulační engine a C++

- Výsledky jsou věrohodné: silnější hráč vyhrává častěji a s rozdílem síly se zápas zkracuje ([měření](#12-měření-pokusy-a-testy)).
- Determinismus hlídají pevné otisky ([`tests/domain/test_match_engine_hot_loop_determinism.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tests/domain/test_match_engine_hot_loop_determinism.py)).
- Zápas trvá na měřicím stroji asi 110 ms, sezona FAX tedy asi 10 minut čistých zápasů.
- V profilu je 45 % času vlastní kód enginu, 38 % vestavěné funkce Pythonu, 8 % JSON a hash, 6 % náhodná čísla.
- C++ je jen zapisovač kanonického JSON (234 řádků). Samotný zápas počítá Python. Přepis zápasu do C++ dnešní problémy neřeší.
- Slabé místo: `match_engine.py` má 3 421 řádků a verze enginu se píše ručně.

### Pravidla, turnaje, žebříčky a vývoj hráčů

- Losování i výpočet žebříčku jsou dobře oddělené a kontrolovatelné.
- Chybí generační obměna, dobrovolný konec kariéry a realistická rychlost vývoje (nálezy 2 a 8).
- Zdraví nemá v Gen II číselný vliv.
- Pravidla žebříčku nejdou měnit v čase, což ATP potřebuje.

### Databáze, ukládání a historie

- Úložiště Gen II je nejlepší část projektu: obsah adresovaný hashem, řetěz revizí, transakční Save, opakovatelné příkazy.
- Kazí ho nález 1, chybějící verze enginu a otevření, které roste s historií.
- Databáze Gen I má 111 tabulek bez verze schématu.

### Backend, API, Admin a frontend

- Gen II má přísné kontroly původu požadavku a běží jen na místní adrese.
- Výchozí aplikace je stále Gen I. V kódu je 652 definic cest, z toho 548 v aplikaci Gen I. Až 273 z nich webový klient nejmenuje; je to horní odhad podle textu.
- Frontend: TypeScript v přísném režimu, jen dva výskyty `any`, 4 338 testů prošlo, build prošel.
- Chybí Error Boundary a načítání po částech.

### Šablony a balíčky

- Formát balíčků je promyšlený: typy, otisky, odkazy, atomický zápis ([`domain/run_packages.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/run_packages.py), [`infrastructure/world_package_storage.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/world_package_storage.py)).
- Do Gen II ale nevede plný FAX ani ATP.
- `config` má 403 MB na disku a asi polovinu tvoří kopie.

### Testy a GitHub Actions

- 10 644 backendových a 4 338 frontendových testů, mnoho z nich velmi kvalitních.
- 73 workflow a 8 587 řádků YAML, žádný pravidelný běh.
- Chybí zelená plná sada a povinná kontrola.

### Závislosti na Generation I

- Gen II potřebuje 451 sdílených modulů (165 578 řádků). Gen I proto nejde smazat, jen postupně vyřazovat.
- Jeden týden Gen II načítá i `repositories.py` (14 049 řádků), starý simulační ovladač už ne.
- Asi 71 tisíc řádků mimo Gen II je kandidátem na vyřazení po odstavení starého Adminu.

### Kvalita kódu a technický dluh

- Duplicita je nízká: 3,0 % v backendu, 0,5 % ve webu, 5,3 % v testech.
- Nedosažitelných je jen 32 modulů (5 608 řádků), viz [příloha C](#c-moduly-na-které-nevede-žádná-cesta-z-aplikace).
- 272 funkcí má cyklomatickou složitost nad 30, viz [příloha B](#b-nejsložitější-funkce).
- Dokumentace má 529 souborů v `docs` a 7 324 řádků Masteru. Aktuální stav se v ní hledá těžko.

## 9. Názory a architektonická oponentura

**Celkový názor.** Gen II má dobrý základ a nezaslouží přepis. Největší riziko projektu není technologie, ale šířka rozdělané práce a to, že se výkon ladí na kariéře, která sportovně ještě nefunguje. C++ má smysl nechat malé a rozšiřovat ho jen podle měření. Gen I nejde smazat naráz, protože na ní Gen II stojí.

Co by audit při odpovědnosti na pět let udělal jinak:

1. **Populace před výkonem.** Kariéra na 25 sezon bez zápasů se spočítá za minuty a ukázala by nálezy 2 a 8 dřív než jakýkoli benchmark. Teprve potom má smysl ladit rychlost jedné sezony.
2. **Verze od prvního dne.** Uložená kariéra přežije mnoho verzí enginu. Otisk enginu a povýšení patří do formátu, ne do pozdější opravy.
3. **Výsledky odděleně od důkazů.** Žebříček a historie potřebují výsledek. Log každé výměny je důkaz a patří do vlastního úložiště se svým otiskem.
4. **Ověřovat jednou.** Hash zaručuje, že se data nezměnila. Sportovní kontrola celé historie při každém otevření chrání už jen proti chybě enginu a tu lépe zachytí test nebo samostatný audit.
5. **Paměť měnit až po zápisu.** Nález 1 vznikl tím, že se pomocný stav změnil před potvrzením. Stejné pravidlo by mělo platit pro každou mezipaměť runtime.
6. **Jedna cesta pro uživatele.** Každá větší schopnost by měla být hotová až ve chvíli, kdy ji jde spustit z Adminu, ne z testu.
7. **Menší integrace.** V době auditu bylo otevřených 365 PR a hlavní kandidát měl proti `buuk` 347 commitů. Každá další práce na nezačleněném základu to riziko zvětšuje.

| Kategorie | Obsah |
|---|---|
| Vyřešit hned | Nálezy 1–9 |
| Odstraňovat postupně | Nálezy 10–14 a menší nálezy |
| Dlouhodobé experimenty | Binární kanonický formát místo JSON, komprese logů se společným slovníkem, simulace v procesu odděleném od webového serveru |
| Nechat být | [Kapitola 10](#10-co-je-velmi-dobré-a-neměnit) |

## 10. Co je velmi dobré a neměnit

- **Úložiště Gen II.** Obsah adresovaný hashem, řetěz revizí, transakční Save, opakovatelné příkazy.
- **Pořadí zápisu.** Nejdřív žurnál, potom změna stavu. Nález 1 je chyba v pomocné paměti, ne v tomto návrhu.
- **Náhodná čísla a zaokrouhlování.** [`core/rng.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/core/rng.py) a zaokrouhlené sportovní výpočty. Posun všech mocnin o nejmenší možný krok nezměnil ve 150 zápasech jediný log.
- **Pevné otisky zápasů** jako pojistka proti nechtěné změně pravidel.
- **Výpočet žebříčku** jako čistá funkce s kontrolou úniku budoucích dat ([`domain/rankings/calendar_official.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/rankings/calendar_official.py)).
- **Losování.** 300 losů bez porušení nasazení a volných losů.
- **C++ zapisovač.** Malý, s návratem na Python, ověřovacím režimem a fuzz testy. Nerozšiřovat bez profilu.
- **Kontrakty balíčků** a bezpečný zápis souborů.
- **Kultura odmítnutí.** Engine se při nejistotě raději zastaví, než aby si hodnotu vymyslel.
- **Frontend.** Přísné typy a téměř žádné duplicity.

## 11. Prioritizovaný plán

| Pořadí | Úkol | Nálezy | Kdy |
|---|---|---|---|
| 1 | [Bezpečná data při chybě a aktualizaci](#úkol-1-bezpečná-data-při-chybě-a-aktualizaci) | 1 (hotový), 3, 4, 9, 13 | hned |
| 2 | [Živá populace](#úkol-2-živá-populace) | 2, 8 | hned |
| 3 | [Zelená plná regrese](#úkol-3-zelená-plná-regrese) | 5 | hned |
| 4 | [Společná cesta balíčků FAX a ATP do Gen II](#úkol-4-společná-cesta-balíčků-fax-a-atp-do-gen-ii) | 6, 7 | po začlenění [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) |
| 5 | [Data ATP: šablony, výjimky a práva](#úkol-5-data-atp-šablony-výjimky-a-práva) | kapitola 4 | hned |

Úkoly 1, 2, 3 a 5 na sobě nezávisí a můžou běžet souběžně. Úkoly 1, 2 a 4 rozhodují o formátu dat a determinismu, proto na ně patří nejsilnější dostupný model a nezávislá druhá kontrola. Úkoly 3 a 5 zvládne levnější model.

### Úkol 1: Bezpečná data při chybě a aktualizaci

- **Rozsah:** začlenit [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385). Ukládat do žurnálu otisk výsledku každého kroku a při obnově ho porovnat. Zapsat do každé revize otisk enginu, pravidel a kalibrací. Přidat náhled a zahození odmítnutého draftu. Srozumitelně hlásit plný disk a zamčenou databázi.
- **Začít u:** [`experiment_gen2/runtime_l5.py:1778-1830`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l5.py#L1778-L1830), [`api/gen2_managed_admin.py:437-439`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/api/gen2_managed_admin.py#L437-L439)
- **Hotovo, když:** odmítnutý zápis nezmění uložená data, změna enginu nikdy tiše nezmění výsledek, draft jde prohlédnout i zahodit a uložené revize jsou vždy čitelné.
- **Pozor:** uložené revize se nesmí zpětně přepisovat. Nové údaje patří do nové verze formátu.

### Úkol 2: Živá populace

- **Rozsah:** roční příchod hráčů při přechodu sezony, dobrovolný konec kariéry a nová rychlost vývoje.
- **Začít u:** [`application/calendar_tour_service.py:1268-1316`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/calendar_tour_service.py#L1268-L1316), [`application/native_calendar_cohort_service.py:150-154`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/native_calendar_cohort_service.py#L150-L154), [`domain/players/calendar_sporting_week.py:31`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/players/calendar_sporting_week.py#L31)
- **Hotovo, když:** 27 sezon bez zápasů udrží dohodnutý počet hráčů, věkové složení a dost lidí i pro týden s Grand Slamem.
- **Rozhodne vlastník:** cílový počet aktivních hráčů, četnost dobrovolného konce, rychlost vývoje.
- **Pozor:** větší populace změní výkon i paměť. Dosavadní měření s 1 040 hráči pak nebudou stačit.

### Úkol 3: Zelená plná regrese

- **Rozsah:** rozdělit sadu na části pod jednu hodinu, spouštět ji každou noc, vyřešit 13 testů z [přílohy A](#a-testy-které-padají-a-kontroly-pr-je-nespouštějí) a zavést povinnou kontrolu na `buuk`.
- **Začít u:** [`.github/workflows/full-test-suite.yml`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/.github/workflows/full-test-suite.yml), [`tools/run_pr_critical_shard.py`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/tools/run_pr_critical_shard.py)
- **Hotovo, když:** celá sada projde a bez ní nejde do `buuk` nic začlenit.
- **Rozhodne vlastník:** povinnou kontrolu v nastavení repozitáře.
- **Pozor:** testy se nesmí vypínat ani přeznačovat. U osmi z nich je nejdřív potřeba zjistit, jestli chybuje test, nebo engine.

### Úkol 4: Společná cesta balíčků FAX a ATP do Gen II

- **Rozsah:** přesunout plán FAX ze složky testů do verzovaného balíčku a nabídnout v Adminu profil v plném měřítku. Napojit vyřazovací turnaje ATP. Umožnit plán budoucích pravidel žebříčku a přidání další sezony do kariéry.
- **Začít u:** [`experiment_gen2/native_fax_v03_season.py:114-116`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/native_fax_v03_season.py#L114-L116), [`application/atp_sourced_edition.py:77-100`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/atp_sourced_edition.py#L77-L100), [`experiment_gen2/runtime_l2.py:922-923`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/runtime_l2.py#L922-L923)
- **Hotovo, když:** v Adminu jde odehrát sezona FAX a ATP 2024–2025 s osmi Grand Slamy, Save, restartem a otevřením třetí sezony.
- **Závisí na:** začlenění [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) a schválených profilech z úkolu 5.

### Úkol 5: Data ATP: šablony, výjimky a práva

- **Rozsah:** schválené šablony turnajů a seznam odchylek, chybějící pravidla pro osm let, písemně vyřešená práva.
- **Začít u:** [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258), [`docs/ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/docs/ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md), [`docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/docs/TENNIS_DATA_RIGHTS_RELEASE_GATE.md)
- **Hotovo, když:** profily 2024–2025 jsou schválené, pravidla všech 27 sezon doložená a práva písemně vyřešená.
- **Rozhodne vlastník:** způsob schvalování, práva a viditelnost repozitáře.
- **Pozor:** pravidla projektu pozastavují další systematický sběr z ATP, dokud práva nejsou vyřešená.

### Potom

1. Gen II ve Windows se zálohou a exportem (nález 11). Před vydáním je nutné.
2. Logy zápasů odděleně (nález 12), ještě před dlouhým během ATP.
3. Dlouhé akceptační běhy, rozdělené na sezony s uloženým stavem.
4. Rozhraní místo přepisování funkcí a vyřazování Gen I (nález 14).

### Vzkazy pro běžící práce

- **Cold Reopen a Restore ([#2381](https://github.com/Jasmetk0/squash-tour-beta/pull/2381)):** cílem je kariéra s 27 sezonami. Měřit po třech sezonách, ne po jedné.
- **Paměť a výkon ([#2379](https://github.com/Jasmetk0/squash-tour-beta/pull/2379), [#2384](https://github.com/Jasmetk0/squash-tour-beta/pull/2384)):** měřit i s asi 6 000 hráči, ne jen s 1 040.
- **Integrace ([#2380](https://github.com/Jasmetk0/squash-tour-beta/pull/2380), [#2383](https://github.com/Jasmetk0/squash-tour-beta/pull/2383)):** hned po [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) začlenit [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385) a [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256). Bez #2256 bude v Masteru starší rozsah ATP; čeká tam konflikt v `CURRENT_STATE.md`.
- **Meziplatformní determinismus ([#2382](https://github.com/Jasmetk0/squash-tour-beta/pull/2382)):** zkontrolovat zaokrouhlení v [`domain/players/turn_pro_perception.py:214`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/players/turn_pro_perception.py#L214) a hledání knihovny v [`experiment_gen2/l5hash.py:40-49`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/l5hash.py#L40-L49).

### Otevřená rozhodnutí pro vlastníka

1. Schvalovat turnaje ATP po šablonách a zvlášť jen výjimky, nebo každý zvlášť? Audit doporučuje šablony.
2. Jak vyřešit práva k historickým datům a viditelnost repozitáře, ve kterém leží?
3. Kolik aktivních hráčů má kariéra dlouhodobě mít a jak častý má být dobrovolný konec?
4. Jak rychle se mají hráči vyvíjet?
5. Stačí pro akceptaci FAX plán se 76 turnaji, nebo musí mít 80?
6. Kvalifikace ATP: podle [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) má 114 ze 123 vyřazovacích turnajů dvakrát víc nasazených než pravidlo v Masteru. Přizpůsobit turnaje, nebo přidat druhé pravidlo?
7. Smí se staré logy zápasů po čase mazat?

## 12. Měření, pokusy a testy

Skripty jsou v [`docs/diagnostics/independent_engine_audit_20261222`](../diagnostics/independent_engine_audit_20261222). Patří ke commitu `84ddcd2d7`, na `buuk` část potřebných modulů chybí. Složku je proto potřeba zkopírovat do pracovní kopie tohoto commitu a spouštět z jejího kořene. Skripty vytvářejí jen dočasné soubory a každý skončí asi do minuty:

```bash
PYTHONPATH=src:. python docs/diagnostics/independent_engine_audit_20261222/failed_step_write.py
```

| Otázka | Výsledek | Omezení | Skript |
|---|---|---|---|
| Je kariéra přesná po odmítnutém zápisu? | Ne: 0 nebo 8 přihlášek místo 4. S opravou ano. | Zkoušela se zamčená databáze, ne plný disk | [`failed_step_write.py`](../diagnostics/independent_engine_audit_20261222/failed_step_write.py) |
| Co udělá změna enginu s draftem? | Jeden slot projde s jiným otiskem, dva sloty zamknou kariéru, kontrola je v pořádku | Jedna změněná konstanta, malý turnaj | [`recovery_after_engine_change.py`](../diagnostics/independent_engine_audit_20261222/recovery_after_engine_change.py) |
| Kolik hráčů zbude bez nových? | 295 z 1 000 po 25 sezonách, 215 po 26 | Výpočet, bez zápasů | [`population_projection.py`](../diagnostics/independent_engine_audit_20261222/population_projection.py) |
| Jak rychle rostou mladí? | +1,0 bodu za 10 sezon, +1,04 za 15 | 120 hráčů, jeden zápas týdně | [`development_rate.py`](../diagnostics/independent_engine_audit_20261222/development_rate.py) |
| Vyhrává silnější hráč? | Rozdíl 0: 48 %, 2: 64 %, 5: 83 %, 10: 96 %, 20: 100 % | 200 zápasů na bod, přesnost asi ±6 bodů. U rozdílu 5 daly další série 68–83 %, dohromady 77 % z 980 zápasů. | [`match_strength.py`](../diagnostics/independent_engine_audit_20261222/match_strength.py) |
| Změní výsledky jiná matematická knihovna? | Ne, 0 rozdílů ve 150 zápasech | Jen mocniny ve výpočtu únavy | [`float_sensitivity.py`](../diagnostics/independent_engine_audit_20261222/float_sensitivity.py) |
| Drží los nasazení a volné losy? | 300 losů, 0 porušení | Velikosti 8 až 128 | [`draw_placement.py`](../diagnostics/independent_engine_audit_20261222/draw_placement.py) |
| Jak velký je zápas v databázi? | 111 až 122 kB, bez logů asi 330 B | 4 zápasy | [`match_log_size.py`](../diagnostics/independent_engine_audit_20261222/match_log_size.py) |
| Zpomalují uložené revize? | Ne, krok trvá 0,18–0,22 s na začátku i na konci | 200 hráčů, 158 a 348 revizí, bez turnajů | [`ledger_growth.py`](../diagnostics/independent_engine_audit_20261222/ledger_growth.py) |
| Zpomaluje dlouhý plán? | Ne, prázdný týden trvá 1,0–1,5 s | Tři týdny bez turnajů | [`planned_seasons.py`](../diagnostics/independent_engine_audit_20261222/planned_seasons.py) |
| Kolik kódu Gen I potřebuje Gen II? | 451 sdílených modulů staticky, 31 přepsaných jmen za týden | Dynamické importy se nepočítají | [`gen1_dependency.py`](../diagnostics/independent_engine_audit_20261222/gen1_dependency.py) |
| Jak velká bude kariéra ATP? | Viz [odhad velikosti](#odhad-velikosti) | Přepočet, ne měření | [`atp_scope.py`](../diagnostics/independent_engine_audit_20261222/atp_scope.py) |

### Spuštěné testy

| Sada | Výsledek |
|---|---|
| Frontend | 4 338 z 4 338 prošlo; typová kontrola a build prošly |
| `tests/domain` | vše prošlo |
| `tests/infrastructure` a `tests/tools`, jen testy nevybírané kontrolami PR | 1 053 prošlo, 1 selhal kvůli kódu, 21 kvůli prostředí auditu, 1 přeskočen |
| `tests/application`, nevybírané | 206 prošlo, 11 selhalo; sada nedoběhla do konce |
| `tests/api`, nevybírané | 165 prošlo; sada nedoběhla do konce |

### Testy opravy nálezu 1

Běžely na commitu `6346d3242a4f7af5b3d89a2c59fc70cc7eb8124a` v Pythonu 3.11, pokud není uvedeno jinak. Další commit v PR jen zjednodušuje pomocnou funkci nového testu; ten na něm prošel znovu. Výsledky kontrol na GitHubu jsou v [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385).

| Kontrola | Výsledek |
|---|---|
| Nový test `tests/api/test_gen2_refused_step_write.py` | s opravou projde, bez ní selže u přihlášek |
| Jen jedna z obou částí opravy | test selže, potřebné jsou obě |
| Stávající testy Gen II z `buuk` | 49 z 49 prošlo |
| Nový test na kódu sloučeném s [#2360](https://github.com/Jasmetk0/squash-tour-beta/pull/2360) a s [#2379](https://github.com/Jasmetk0/squash-tour-beta/pull/2379) | prošel |
| 56 testů úložiště a obnovy na kódu sloučeném s [#2371](https://github.com/Jasmetk0/squash-tour-beta/pull/2371) (Python 3.13) | 55 prošlo, 1 přeskočen |
| Automatická kariéra přes dvě sezony na kódu sloučeném s #2371, odmítnuto všech 116 kroků (Python 3.13) | poslední revize je stejná jako bez rušení |

Celá regresní sada s opravou neběžela.

## 13. Vyvrácené domněnky

Uvedené proto, aby je nikdo neověřoval znovu.

- **„Jiná matematická knihovna změní výsledky zápasů.“** Nezměnila ani jeden log. Zaokrouhlování ve výpočtech únavy funguje.
- **„Stovky uložených revizí zpomalí Save.“** Krok i kontrola řetězu mají stálou cenu na revizi.
- **„Plán na 25 sezon zpomalí každý týden.“** Přibude jen čas při založení a otevření.
- **„Po odmítnutém zápisu je kariéra v pořádku.“** Audit si to nejdřív myslel, protože zkoušel pozdější běžný týden, kde to platí. U ručních přihlášek a v prvním týdnu kariéry to neplatí ([nález 1](#nález-1-po-odmítnutém-zápisu-se-uloží-špatné-přihlášky)).

## 14. Omezení auditu

- **Výběr.** Audit četl do hloubky jen části, na kterých stojí nálezy. Zbytek posoudil podle struktury, metrik a testů.
- **Velikost.** Vlastní měření běžela na malých kariérách: 8 až 1 040 hráčů, s turnaji nejvýš dvě sezony, bez turnajů nejvýš osm. Čísla pro 25 až 50 sezon jsou přepočty, ne měření.
- **Převzatá čísla.** Růst databáze, paměti, otevření a Restore mezi 1. a 2. sezonou pochází z měření v repozitáři na starším commitu. Stav podkladů ATP pochází z [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258).
- **Prostředí.** Linux v kontejneru, ne referenční PC s Windows. Většina měření běžela v Pythonu 3.13, CI používá 3.11.
- **Úsudek.** Známky, priority a názory jsou úsudek auditu, ne rozhodnutí vlastníka.
- **Nezávislost.** Autor auditu napsal i opravu [#2385](https://github.com/Jasmetk0/squash-tour-beta/pull/2385). Její nezávislou kontrolu má udělat někdo jiný.
- **Čas.** Dokument popisuje stav 22. prosince 2026. Kandidáti se dál mění.

### Co prověřeno nebylo

- Taktika, tempo a řízení sil uvnitř zápasu, podrobná pravidla let a stroke, zranění.
- Přihlášky do detailu, divoké karty, náhradníci, skupinové a smíšené formáty, prize money.
- Season Builder, forky kariéry, většina čtení pro Viewer a většina zapisovacích cest API.
- Jednotlivé obrazovky a použitelnost.
- Správnost historických dat ATP a kalibrace světa Earth.
- Skutečné chování na Windows a skutečný výpadek napájení.
- Běh na tři a víc sezon na současném kandidátovi.
- Celý Master a `CURRENT_STATE.md`. Audit četl jen části, které se týkají nálezů.

## 15. Přílohy

### A. Testy, které padají a kontroly PR je nespouštějí

| Test | Na `buuk` | Hláška |
|---|---|---|
| `tests/application/test_app_bootstrap.py` (4 testy) | 3 ze 4 | `beta_engine.main` už nemá `build_runtime`. Import se přesunul do funkce, testy jsou zastaralé. |
| `tests/application/test_authoritative_simulation_stabilization.py::test_terminal_walkover_closes_canonical_tournament_with_stage_points` | ano | `tournaments lack authoritative cross-event or general-draw Simulation Slot chronology` |
| `tests/application/test_authoritative_slot_matches.py::test_multi_event_authority_is_canonical_across_registry_insertion_order` | ano | `not enough values to unpack (expected 3, got 2)` |
| `tests/application/test_authoritative_slot_matches.py::test_multi_event_chronology_blocker_has_no_authoritative_mutation` | ano | jiná hláška, než test čeká |
| `tests/application/test_authoritative_slot_matches.py::test_post_cutoff_walkover_commits_group_without_sporting_effects` | ano | příčinu audit nezkoumal |
| `tests/application/test_authoritative_slot_matches.py::test_retry_conflict_exactly_once_branch_isolation_and_faults` | ano | příčinu audit nezkoumal |
| `tests/application/test_authoritative_slot_matches.py::test_same_adopted_event_is_branch_safe_and_legacy_registry_is_read_only` | ano | příčinu audit nezkoumal |
| `tests/application/test_authoritative_slot_matches.py::test_two_real_owned_branches_keep_independent_slot_histories` | ano | příčinu audit nezkoumal |
| `tests/infrastructure/test_ranking_revision_install.py::test_install_recapture_retry_and_original_command_replay` | ano | `Ranking restore target is read-only` |
| `tests/api/test_gen2_native_validation.py::test_generated_native_main_rolls_season_after_fork_and_save_crash` | test tam není | Odpověď po restartu nově obsahuje `draft_recovery`, test ho nečeká. |

U osmi testů z `test_authoritative_*` a `test_ranking_revision_install.py` audit nerozhodl, jestli je zastaralý test, nebo chyba enginu.

Kolik testů kontroly PR nevybírají: `api` 1 098, `application` 878, `tools` 818, `domain` 550, `experiment_gen2` 387, `infrastructure` 258, ostatní 6.

### B. Nejsložitější funkce

| Složitost | Řádků | Funkce |
|---:|---:|---|
| 262 | 1 030 | `restore_saved_simulation_slots` · [`infrastructure/db/simulation_slot_state.py:3624`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/db/simulation_slot_state.py#L3624) |
| 194 | 260 | `authenticated_lineage` · [`experiment_gen2/l5store.py:380`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/experiment_gen2/l5store.py#L380) |
| 178 | 663 | `_position` · [`application/authoritative_run_simulation_driver.py:12459`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/authoritative_run_simulation_driver.py#L12459) |
| 176 | 1 669 | `remap_coupled_player_slot_history` · [`infrastructure/db/player_slot_fork_remap.py:1086`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/db/player_slot_fork_remap.py#L1086) |
| 172 | 1 133 | `create_branch_from_saved_revision_atomically` · [`infrastructure/db/repositories.py:3483`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/db/repositories.py#L3483) |
| 165 | 886 | `save_viewer_branch_selection_atomically` · [`infrastructure/db/repositories.py:6576`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/db/repositories.py#L6576) |
| 160 | 696 | `CalendarTourService._apply` · [`application/calendar_tour_service.py:1463`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/application/calendar_tour_service.py#L1463) |
| 146 | 565 | `TournamentDrawRevision.validate_scope` · [`domain/tournaments/draw_revision_authority.py:126`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/tournaments/draw_revision_authority.py#L126) |
| 128 | 905 | `restore_branch_saved_revision_atomically` · [`infrastructure/db/repositories.py:5478`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/infrastructure/db/repositories.py#L5478) |
| 125 | 416 | `TournamentDrawInputAuthority.validate_structure` · [`domain/tournaments/draw_input_authority.py:235`](https://github.com/Jasmetk0/squash-tour-beta/blob/84ddcd2d766e9634f12069e62759d7a99fd499e5/src/beta_engine/domain/tournaments/draw_input_authority.py#L235) |

Funkce `authenticated_lineage` v úložišti Gen II obsahuje i pravidla pokusných kariér FAX. Ta by měla přejít mimo úložiště.

### C. Moduly, na které nevede žádná cesta z aplikace

Nedosažitelný neznamená zbytečný. Část z nich používají testy a měřicí skripty.

- `experiment_gen2`: `native_fax_v03_season` (770 řádků), `l5_resilience_guard` (356), `fax_w61_overlap` (182), `fax_opening_inspection` (174), `fax_second_preview` (100), `saved_entry_opportunity` (58)
- `application`: `fax_reference_v03_finals_plan` (365), `native_fork_sporting_service` (356), `earth_realism_audit` (293), `calendar_saved_knockout_points_bridge` (276), `calendar_saved_match_knockout_bridge` (229), `fax_reference_v03_ranking_points` (227), `fax_second_season` (224), `calendar_saved_tournament_ranking_bridge` (220), `fax_reference_v03_calendar_preview` (209), `scheduled_knockout_results` (145), `earth_research_identity` (144), `calendar_knockout_staging` (109), `fax_reference_player_draw` (85), `calendar_engine_knockout_staging` (62), `fax_reference_v03_qualification_wild_cards` (52), `native_fork_baseline_preparation` (50), `native_fork_baseline_installation` (23)
- `domain`: `native_fork_sporting` (283), `tournaments/calendar_knockout_ranking_evidence` (197), `tournaments/calendar_knockout_engine_witness` (178), `tournaments/entry_opportunity_diagnostics` (124), `models` (7)
- ostatní: `diagnostics/pre_alpha_performance` (73), `infrastructure/database` (29), `core/engine` (7), `diagnostics/__init__` (1)
