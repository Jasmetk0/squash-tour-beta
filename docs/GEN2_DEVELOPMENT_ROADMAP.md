# Generation II — technologická roadmapa

**Rozhodnutí vlastníka projektu, 14. 12. 2026.** Dlouhodobý vývojový směr
dohodnutý v koordinačním chatu. Tento dokument zaznamenává strategii,
cíle a podmínky dokončení technologických etap; není druhým Masterem,
novou release gate ani zadáním k okamžité implementaci všech bodů.

Autoritou pro sportovní pravidla, produktový rozsah a akceptaci zůstává
[SQUASH_ENGINE_MASTER_VISION.md](../SQUASH_ENGINE_MASTER_VISION.md),
zejména §31.28, §31.41 a §36, a novější výslovná rozhodnutí vlastníka.
Respektovat [AGENTS.md](../AGENTS.md), [ROADMAP.md](../ROADMAP.md),
[CURRENT_STATE.md](../CURRENT_STATE.md), [testovací politiku](PRE_ALPHA_TEST_POLICY.md)
a [release compliance gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md).
Všechny Packages simulují squash; odlišují se světem, daty a pravidly.

## Návaznost po Phase 6

[Původní rozhodnutí vlastníka](https://github.com/Jasmetk0/squash-tour-beta/tree/ad73046437f1ec0bca2aac925b2d4df79ff315bd/docs) zůstávají v platnosti. [Dokončená interní zkouška](https://github.com/Jasmetk0/squash-tour-beta/blob/5470f6796c5416d6f48f70b31a494a310193de58/docs/diagnostics/gen2_phase6/README.md) prokázala hraní ve W61 a devět dočasných obnov. Na [buuk po #2192](https://github.com/Jasmetk0/squash-tour-beta/commit/642e209574408af660c8c44713e6e6133812aad9) je společný základ devíti PR. Přímý Admin a Finals se ověřují samostatně v #2189. [Předání Phase 7](https://github.com/Jasmetk0/squash-tour-beta/pull/2177) obsahuje průběžný stav, včetně hranic úložiště. Schválený scénář S2 s 81 edicemi je dosud plán. Poznámky k běžící Phase 6 níže zachycují stav v okamžiku původní dohody.

## 1. Schválený směr

Cílem je maximálně efektivní, rychlá, úsporná, stabilní, udržovatelná,
škálovatelná a skutečně hratelná Generation II. Nejde pouze o čas simulace.
Zachovat úplnou sportovní historii, determinismus, pravidla, původ dat,
bezpečné Save/Restore, reprodukovatelnost, přenositelnost a kompatibilitu.
Výkon nesmí vzniknout oslabením těchto kontraktů ani testovacího pokrytí.

Orientační dlouhodobé rozdělení úsilí: 40 % hybridní engine/MatchEngine,
25 % historie, rankingy a škálovatelnost, 20 % testovací infrastruktura,
15 % funkcionality a produktová akceptace. Tedy 65/20/15 v původním členění.
Nejde o pevný rozpočet kreditů, hodin ani povinné rozdělení každého bloku.
Dočasně upřednostnit integraci, hratelnost a skutečné blokátory.

**Gen III nezahajovat.** Úplný přepis bez zásadního doloženého důvodu
není cílem. Python, C++, případně Rust, jsou prostředky, nikoliv měřítko
úspěchu. Využívat existující experimenty a profilování; nepřidávat složitost
jen kvůli izolovanému benchmarku.

## 2. Pět technologických etap

Číslování těchto etap se liší od historických pracovních bloků Work Phase 1–6
a jejich pokračování. Etapy se mohou překrývat. Dokončení se eviduje podle
konkrétních důkazů na společné verzi, nikoliv počtu PR nebo řádků kódu.

### 1 — Gen II Consolidation

Sjednotit perspektivní, správné a měřitelně přínosné dosavadní implementace.
Prověřit předky, duplicity, společný diff, oprávnění, bezpečnost a regresní
rizika. Udržovat Gen I jako kompatibilní cestu a nezávislou referenci.

Podmínky dokončení:
- Schválené kandidáty bezpečně integrovat do buuk, ověřit přesný společný SHA
  a příslušné CI/akceptace včetně kontrol mimo Draft.
- Opravit blokující bezpečnostní, datové, sportovní a Code Health problémy;
  evidovat neblokující historický dluh a řešit ho průběžně.
- Vyhodnotit rozpracované experimenty (přijmout, odložit, odmítnout).
  Není povinné začlenit každý experiment.
- Zelené izolované PR nenahrazují společný důkaz. Neobcházet CodeScene,
  SonarCloud ani jiné kontroly. Fast CI <20 min není překážkou postupu.

### 2 — Gen II Playability

Převést technologii na pohodlné skutečné hraní: Admin, aktivní stav oddělený
od rozsáhlé historie, Preview, Execute, potvrzení, Save, restart a Restore.
Ověřit FAX a ATP v rozsahu současného Masteru, nezaměňovat syntetické piloty
za celé akceptační scénáře. Zachovat viditelnost a oprávnění jednotlivých
rozhraní; neověřenou/dílčí historii neoznačovat za úplně ověřenou.

Podmínky dokončení:
- Skutečný integrovaný uživatelský průchod v prohlížeči na pozdní historii;
  platná sportovní akce, Save a pokračování po restartu, bezpečnost při
  souběžném historickém čtení a změně Saved/Working Draft.
- Ověřená obnova referenční kariéry a správné hranice režimů a dat.
- Praktická odezva, spotřeba prostředků a omezení doloženy; referenční
  Windows zařízení nezaměňovat za linuxový test s omezením CPU.
- Zbývající produktové rozsahy mimo technologickou etapu explicitně
  evidovat; dokončení etapy samo neznamená úplnou pre-alpha akceptaci.

### 3 — Gen II Advanced Performance

Profilovat celý průchod a praktické operace. Podle skutečných úzkých hrdel
zkoumat algoritmy, MatchEngine, rankingy, efektivní historii, serializaci,
kompaktní datové reprezentace, sdílenou paměť, adaptivní paralelizaci,
případné izolované C++/Rust komponenty a Storage Efficiency.
Optimalizovat i CPU čas, RAM, disk, obnovu a praktickou odezvu.
Volitelné kompilované cesty musí zachovat doloženou Python referenci,
bezpečný fallback a podporované platformy; nevyžadovat kompilaci při
běžném startu bez schválení.

Podmínky dokončení:
- Perspektivní hypotézy vyhodnocené, přínosné změny integrované a doložené
  reprezentativními párovými měřeními při shodné práci.
- Závažné regrese a kompromisy vysvětlené, nepřínosné varianty odmítnuté.
- Vyhodnocení výkonnostních cílů proti neměnným referencím; otevřené
  cíle a důvody jejich nesplnění uvést vlastníkovi, neobcházet správnost.
- Při klesající návratnosti nehonit zanedbatelné zisky za cenu složitosti.
  Nezavádět univerzální automatický procentní práh přijetí změny.

### 4 — Gen II Long-term Scalability

Ověřit růst nákladů s populací, hustotou kalendáře, turnaji, zápasy, počtem
sezon a délkou historie. Sledovat, zda jsou náklady praktických operací
přibližně nezávislé na historii, lineární či nepřiměřeně rostoucí.
Úplné ověření všech historických dat má přirozeně jiný rozsah než aktivní
herní čtení; nelze slibovat konstantní čas plného replaye.

Podmínky dokončení:
- Postupně ověřit reprezentativní velké světy a úplné kariéry (např. FAX
  2 a 5 sezon, následně 25 podle Masteru). Delší 50sezonní průchod je
  rozšířené ověření, nikoliv nový povinný pre-alpha gate.
- Doložit růst wall time, CPU, RAM, databáze, dočasného disku a nákladů
  Save/restart/Restore/replay. Řešit podstatné překážky a paměťové úniky.
- Bezpečné checkpointy a obnovitelnost. Nepokládat manifest/otisk bez
  dostupných bajtů za archivovanou kariéru.
- Ověřit víceleté kalendáře, nové edice, životní cykly a rankingy podle
  schválených podkladů; nevytvářet chybějící historická data zpětně.

### 5 — Gen II Final

Finální konsolidace, bezpečnost, správnost, udržovatelnost, stabilita,
kompatibilita a reprezentativní měření celé generace. Vyhodnotit
podporované platformy, bezpečné obnovení, determinismus a nezávislý replay.
Zaznamenat neblokující dluh, dosažené cíle a přesné limity, finální
společný SHA a výsledky. Výchozí režim a případné nahrazení Gen I vyžadují
vlastníkovo rozhodnutí a odpovídající důkazy.

**Dokončení Gen II jako technologie není totožné s dokončením celé
pre-alphy ani povolením externího vydání.** Všechny platné požadavky
Masteru (včetně skutečné 25sezonní akceptace FAXu, dvou celých sezon ATP,
dalších uživatelských průchodů, exportů a referenčního Windows PC)
a samostatné release compliance gates zůstávají nedotčeny.

## 3. Vývojové cíle (ne nové release gates/SLA)

| Oblast | Cíl |
| --- | --- |
| Celkový výkon Gen II | Ambiciózně nejméně 2× proti původní L5, nikoliv strop |
| Fast CI | Stabilně <20 minut celého workflow bez oslabení pokrytí |
| První použitelná obrazovka Adminu | Ideálně do 10 s včetně spuštění |
| Aktivní a opakovaný GET | Ideálně <1 s |
| Detail historické edice | Perspektivní cíl <3 s |
| Kompletní studený GET W60 | Postupně <30 s; zachovat současný limit 120 s |
| Dlouhé kariéry | Bez zbytečného zpomalování a růstu prostředků |
| Zařízení | Efektivní výkonné PC i použitelnost na slabším Windows PC |
| Úložiště | Co nejnižší náklady bez ztráty unikátních dat, historie a obnovitelnosti |

Měřit stejný rozsah práce. Čas prvních API dat není čas vykreslené obrazovky,
aktivní GET není kompletní historická inspekce, rychlost jednoho zápasu
nebo fixture není rychlost celého enginu. Není dovoleno zvýšit limit
nebo vypnout validaci jen pro dosažení cíle. Výsledky nejsou garance.

## 4. Komplexní technologická efektivita

Při významných změnách podle relevance sledovat:

| Oblast | Metriky |
| --- | --- |
| Výpočetní výkon | Wall time, zápasy/s, týdny/sezony, čas MatchEngine |
| Herní operace | Preview, Execute, Save, Inspect, restart, Restore, import/export, ranking, replay |
| UX | Start → použitelná obrazovka a první dostupná akce; odezva při souběhu |
| RAM | Průměr, peak, dlouhodobý růst, držená paměť, úniky; rodič, workeři, celý strom a případně prohlížeč |
| CPU | Celkový CPU čas, využití, jádra, vlákna, workeři a jejich režie |
| Disk / Storage Efficiency | SQLite, WAL, SHM, zálohy, exporty, dočasné soubory, špička potřebného prostoru, skutečně čtené/zapisované bajty, počet logických DB operací, velikost na hráče/zápas/turnaj/týden/sezonu, duplicity a komprese |
| Škálovatelnost | Vývoj nákladů při růstu populace, kalendáře a historie |
| Stabilita a správnost | Pády, timeouty, opakování, integrita, determinismus, bezpečná obnova |
| Energie | Spotřeba a teploty, pouze s důvěryhodnými nástroji a prostředím |
| Kvalita a vývoj | Udržovatelnost, bezpečnost, testy, CI wall time, runner-minuty, fronty, náklady a AI kredity podle dostupnosti |

Rozlišovat měření, odhady a nedostupná data; nepovažovat nepodporovanou
metriku za nulu. Součet RSS může sdílené stránky počítat vícekrát; uvádět
metodiku (případně PSS/USS, pokud spolehlivě dostupné). Logické SQLite
operace nejsou fyzické zápisy na disk. Samostatně měřit cenu instrumentace;
profilovaný čas nezaměňovat s neprofilovaným benchmarkem.
Přínos menší databáze posuzovat společně s náklady CPU, RAM, latencí,
kompatibilitou a obnovou; neomezovat historii kvůli hezkému číslu.

## 5. Benchmarky a historická evidence

Neměnné srovnávací reference:
- A — původní Claude L5, #2031:
  `02d8173b95afd7415e0ea51ad31add79e69d1a00`
- B — integrovaná L5/K-27, #2145:
  `580e8ffb6d095c5f932e9aa7b209dce547338a6f`
- C — integrovaná sekvenční Gen II po #2167:
  `e8fb488147ea606d6083334c53c3f381c972e970`
- D a další — přesně připnuté kandidáty, vždy SHA, konfigurace a rozsah.
  Historické písmeno z konkrétního experimentu nemusí znamenat totéž.
- Gen I — kompatibilní srovnání tam, kde oba runtimy vykonávají stejnou práci.

U každého důležitého benchmarku: přesný SHA, vstupy/otisky, seed, pravidla,
počet hráčů, kalendář, rozsah historie, operace a validace, hardware, OS,
Python a případný ABI/kompilátor, CPU/RAM omezení, worker/config režim.
Kontrolu a kandidáta měřit na stejném stroji a se shodnými vstupy. Podle
možností více opakování a střídání pořadí (např. ABBA), uvádět typickou
hodnotu i rozptyl; jeden průchod označit. Oddělit studený a teplý start,
samotné hraní, Save, obnovu, replay a rozsah validace.
Nemíchat absolutní časy z různých runnerů ani sčítat procenta z různých
měření. Kontrolovat paritu sportovních výsledků, kompletní historie a
uložených stavů, ne pouze hash jednoho výstupu.

Pracovat s existujícími nástroji:
[GEN2_CONSOLIDATION.md](GEN2_CONSOLIDATION.md),
[controlled benchmark harness](../tools/gen2_controlled_bench/README.md),
[RUN_STORAGE_MEASUREMENT.md](RUN_STORAGE_MEASUREMENT.md),
[RUN_STORAGE_PROFILE_COMPARISON.md](RUN_STORAGE_PROFILE_COMPARISON.md).
Nezdvojovat infrastrukturu. Strukturované souhrny, zamítnuté hypotézy
i pozitivní důkazy uchovávat s odkazy na workflow a později je využívat
v [Squash Engine Archive](https://github.com/Jasmetk0/squash-engine-archive).
Ukládání soukromých originálů řeší samostatný
[plán úložiště](SQUASH_ENGINE_PRIVATE_STORAGE_PLAN.md).

### Úrovně měření (dle rizika a relevance)

| Úroveň | Účel |
| --- | --- |
| L1 | Rychlé základní kontroly běžné změny |
| L2 | Párové benchmarky významné optimalizace |
| L3 | Komplexní technologické měření milníku |
| L4 | Dlouhé zátěžové testy a dokončení etap |
| L5 | Hloubkové profilování konkrétního problému |

Úrovně nejsou generace enginu ani nová povinná CI matice. Nenutit každé PR
spouštět všechny benchmarky. Zachovat plnou stávající regresi a release
gate. Šetřit AI kredity, nezahlcovat runnery duplicitními běhy.

## 6. Organizace, návaznost a hranice

Vlastník rozhoduje o produktových změnách, merge a vydání. Koordinační
chat vyhodnocuje důkazy, priority, závislosti a připravuje zadání;
hlavní Work implementuje/koordinuje, specializovaní agenti pracují na
oddělených úkolech. Před rozhodnutím znovu ověřit buuk, SHA, PR a kontroly.
Po každém významném pracovním bloku aktualizovat trvalé předání s přesnými
SHA, stavem workflow, výsledky, závislostmi, blokátory, checkpointy a dalším
krokem. Viz [#2177](https://github.com/Jasmetk0/squash-tour-beta/pull/2177).
Stav se zde nezamrazuje; živé předání má přednost pro aktuální důkazy.

Aktuální priorita z dohody 14. 12.: nechat doběhnout Phase 6,
vyhodnotit přesný společný kandidát, bezpečně začlenit ověřené změny,
dokončit hratelný Admin a referenční kariéry. Tento zápis nesmí přerušit
běžící Work, spouštět nový rozsáhlý blok ani měnit jeho větve.

- [Rozšířený návrh druhé sezony FAX](FAX_REFERENCE_SEASON_2_VARIANT.md)
  je připravený podklad pro budoucí práci, nikoliv změna stávajícího
  povinného 80edicového referenčního scénáře.
- Google Drive je schválený směr soukromého úložiště s celkovým projektovým
  rozpočtem 30 GB. Propojení, autentizace a retence dosud neimplementované.
- Budoucí politika seedů (oddělení technické a sportovní identity) zůstává
  otevřená; žádná změna historických seedů nebo výchozího režimu.
- Master v91 [Draft #2188](https://github.com/Jasmetk0/squash-tour-beta/pull/2188)
  má vlastní produktové návrhy. Run Diversity Testing, rozsáhlá kalibrace,
  nastavitelné profily zařízení a další nové strategie projednat po pěti
  technologických etapách; nevytvářet nová aktivní zadání či release gates.
  Současné závazné testy běží nadále. Kalendáře tvoří nebo schvaluje vlastník;
  engine může pomáhat editovatelným návrhem, ne autonomně měnit svět.
