# Zadání pro koordinátora a specialisty

**Plán z 16. 12. 2026, aktualizace 17. 12.** Zadání jsou připravená k předání. Neznamenají, že už někdo pracuje. Radim předá vybranou část společně s úvodem. Větve jsou návrhy. Pokud už někdo úkol převzal, navaž po dohodě na jeho ověřený HEAD. Doporučení modelu vyjadřuje potřebnou náročnost. Záleží na dostupné nabídce.

## Společný úvod k předání

Pracuj v Jasmetk0/squash-tour-beta podle AGENTS.md, Masteru, [stavu](../../CURRENT_STATE.md), [předání](../AI_REVIEW_HANDOFF.md) a [testovací politiky](../PRE_ALPHA_TEST_POLICY.md). Ověř živý buuk, cílový SHA, otevřené PR a poslední rezervaci v [#2243](https://github.com/Jasmetk0/squash-tour-beta/issues/2243). Použij izolovanou kopii. Nemerguj, neměň cizí větev, ochrany, distribuci ani licenci. Nevystavuj soukromá data. Sdílený soubor upravuje pouze jeho určený správce. Předej diff, přesné revize, vstupy, spuštěné kontroly, chyby i přeskočení, dopad na hráče, návratový postup a první neověřený krok. U rizikových změn proveď samostatnou kontrolu chybových stavů.

## 0 · Hlavní koordinátor

**Ponechat zde.** Výchozí model Sol High; Astra selektivně pro složitou integraci, integritu nebo nezávislou revizi. Základ buuk; Codex aktuálně vlastní [#2261](https://github.com/Jasmetk0/squash-tour-beta/pull/2261) na `work/phase10-runtime-consolidation`, kumulativní #2247/#2253/#2254/#2259/#2260. Koordinátor nepřepisuje tuto větev; vlastní #2256, #2257, úklid a integrační rozhodnutí. Spravuji pořadí, společná rozhraní, finální workflow, dokumentaci a doporučení pro Radima. Nejprve přezkoumám W4/W6 a výsledné rozdíly v datech. Před sloučením každého navazujícího kroku ověřím změnu základu, skutečný checkout, relevantní Ready kontroly, výsledek restartu a replaye. Žádné automatické přepínání Draft ani souběžné přepisování původních PR.

## P0 · Uchování referenčního checkpointu

Radim 16. 12. stáhl ZIP; Codex lokálně potvrdil digest ZIPu a uchované DB kopie. [Retence](FAX_RETENTION.md) před 22. 12. 23:36 CET: zbývá nezávislá privátní kopie mimo zařízení a ověření po načtení. Menší historický W7 vstup #2162 končí už 20. 12. 10:50 CET; jeho uchování je samostatné. Nezávislé vývojové úkoly mohou pokračovat souběžně. Nekompresuj ani nemigruj jedinou kopii. Odpovědnost za bezpečné uchování má hlavní koordinátor. Dokud není kopie ověřená, neoznačuj úkol za splněný.

## 1 · První Codex se soukromým lokálním během

**Historické zadání, dokončená částečná akceptace 16. 12.** [Předání Codexu](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7786954197) ověřilo lokální ZIP/DB a menší Gen II obnovu; W6 převod zastaven bez L5 z bezpečnostních důvodů. Neopakovat historickou migraci pouze pro kompatibilitu. Následující původní zadání zůstává pro rozsah evidence, nikoliv další aktivní práce.

**Astra Extra High ·** `verify/phase9-fax-recovery` z [#2254](https://github.com/Jasmetk0/squash-tour-beta/pull/2254) na 637396937bc13b21decb34bd37add27c84869f6f. Vlastníš pouze lokální diagnostiku a případný nový malý regresní test. Získané databáze nesmí do veřejného CI ani do Gitu.

Ověř příčinu neúspěšného otevření po restartu z [49632520661](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49632520661). Porovnej W4 na history-four bez vytvoření přihlášek 005/006 a W6 na history-seven s platnými vstupy. Změř první aktivní odpověď, úplné ověření, teplé opakování a dobu v klientovi. Zachovej 120 s. Spusť trvalou regresi z tests/api/test_fax_native_opening.py a kontrolu tests/api/test_gen2_saved_seasons.py. Na kopii vyzkoušej W6 → Restore W4 → migraci → pokračování přes Save a nový proces až do W6. Ověř původní zdroj, čtyři složky obnovy, pořadí, body, udělené výsledky, větve a úplný replay bez kotvy. Pokud chybí důvěryhodný vstup, odděl syntetický výsledek a přesně pojmenuj chybějící důkaz. Nepřepisuj kvůli měření jádro. Vrať nejmenší reprodukci a návrh místa opravy.

## 1b · Phase 10 – přímá tvorba a první skutečný sportovní průchod

**Dokončeno v kandidátovi, nemergováno; pokračování 17. 12. viz 1c.** Codex Desktop · Sol High. [#2259](https://github.com/Jasmetk0/squash-tour-beta/pull/2259) `41a33dd113710d104c57c41f854c25b5fa1dbc5b` je první samostatný custom L5 kořen s doloženým malým průchodem bez zápasů. Další ohraničená práce `work/phase10b-native-sporting-playability`: skutečně odehraný turnaj od nativně založeného Runu, validní balíček/los, body, Save/restart/Restore/replay. Respektovat [review koordinátora](https://github.com/Jasmetk0/squash-tour-beta/pull/2259#issuecomment-7787671764); neprovádět další historickou migraci nebo plnou sezonu bez základního sportovního důkazu. Nezasahovat do CI ani dokumentačního PR.

## 1c · Aktivní Codex — stabilizace konsolidace

**Sol High ·** existující `work/phase10-runtime-consolidation`, #2261 HEAD z kontroly ec8ed845. Všechny předchozí fáze jsou v kumulativním stromu; nový Native Cup již prošel kritickým CI. [Review koordinátora](https://github.com/Jasmetk0/squash-tour-beta/pull/2261#issuecomment-7800319800): konkrétní dvě bezpečnostní hlášení a časové limity referenčního FAX. Zachovej existující operation deadlines, vyřeš příčinu, používej odloženou nákladnou akceptaci až pro stabilní finální revizi. Neprováděj novou migraci jen pro historickou kompatibilitu ani Phase 10C. Následující návrh Q/Main a obecného skládání balíčků předat až po přezkoumání začlenění #2261, společně s #2258; bez paralelní implementace typů formátů.

## 2 · Souběžně s 1, specialista CI

**Převzato hlavním koordinátorem 16. 12.** Konsolidace #2223 a #2229 je v [draft #2257](https://github.com/Jasmetk0/squash-tour-beta/pull/2257). Nezakládat duplicitní implementaci. [Přesný rozbor chyby a návrh opravy](FAST_CI.md) ověřil 14 receiptů: tři shardy novější image, ostatní deklarované funkční identity shodné. Nejprve cílené negativní a pozitivní testy důkazu, finální matici pustit na stabilním post-#2261 základu. Univerzální závěrečná kontrola zůstává další samostatnou etapou. Žádné vypnutí ochrany.

**Sol High ·** `ci/phase9-selection-evidence` z ověřeného buuk. Porovnej [#2223](https://github.com/Jasmetk0/squash-tour-beta/pull/2223) a [#2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229). Vlastníš izolované pomocné nástroje a jejich testy. Sdílený ci.yml předáš jako návrh změny koordinátorovi. Zachovej obě sady podmínek, nejužší doložený výběr a bezpečný postup pro neznámou cestu. Ověř [matici konečné kontroly](FAST_CI.md), selhání Git diff, chybějící SHA, starý artefakt, neúplné a překryté shardy, vynechaný test webu a kombinované PR. Porovnej seznamy ID a příkazy před a po. Neměň současně váhy, ruleset ani počty shardů.

## 3 · Publikace a obranná kontrola

**Sol High ·** `audit/phase9-public-outputs` z buuk, [#2252](https://github.com/Jasmetk0/squash-tour-beta/pull/2252) jen ke čtení. Doplň soupis veřejných výstupů a návrh oddělení sestavení Windows od zveřejnění ZIP. Vlastníš soukromý auditní výstup. Ověř manifest reálného balíku v oprávněném prostředí, seznam závislostí proti skutečným souborům, licence, notices a zdroje FAX. Testuj na syntetickém manifestu, že neočekávané soubory a chybějící původ zastaví publikaci. Zachovej spustitelnost a test restartu. Neměň upload, obsah distribuce ani veřejnou licenci. Pro [#2250](https://github.com/Jasmetk0/squash-tour-beta/issues/2250) pouze ověř stav existujících hlášení a navrhni obranná opatření v neveřejném rozhraní. Nepublikuj citlivé detaily.

## 4 · Po stabilizaci řetězce, Admin a Viewer

**Astra High ·** `ui/phase9-native-career` na znovu ověřeném 63739693 s odděleným porovnáním [browser kandidáta](https://github.com/Jasmetk0/squash-tour-beta/commit/622dfdfbc825299cffb50503ed48a4ed9ed443d8). Vlastníš web/src/pages/gen2 a příslušné browser testy. Koordinátor řeší vstup main.tsx a změny API. Dolož v Chromu na syntetických datech běžné otevření z Adminu, Preview, Execute, Save, ztracenou odpověď, restart, Restore a čistě čtecí Viewer. Zkontroluj dvě uzavřené sezony, izolaci větví a zákaz budoucích informací. Dolož rozdíl mezi prvním ovladatelným zobrazením a dokončeným ověřením. Nevytvářej druhou správu stavu.

## 5 · Výkon a Python/C++

**Astra High ·** `perf/phase9-chain-profile` z izolovaného e7430b23 proti 63739693. Pouze profiler a testy životnosti. Ověř dvě různé cílové revize ve vnořených Restore, další Save, opakovaný cíl, odmítnutí poškozeného předka a shodný replay. Porovnej plnou a omezenou historii metodou A/B/B/A v oddělených procesech na třech hloubkách. Vzorkuj RSS procesu i potomků, CPU, čas, SQLite/WAL, čtení a zápisy a shodu otisků. Změna počtu objektů sama nestačí. Native instrumentaci z [#2255](https://github.com/Jasmetk0/squash-tour-beta/issues/2255) odděl od měření rychlosti a ověř skutečné spuštění C++, Python fallback a shodu bajtů.

## 6 · Soukromá obnova kariér

**Sol High ·** `storage/phase9-restore-proof` nad ověřeným [#2207](https://github.com/Jasmetk0/squash-tour-beta/pull/2207) po kontrole rodičů #2194 a #2189. Jen nástroje phase8 pro úložiště a testy. Připrav reprodukovatelnou obnovu do prázdné cache bez přístupu k originálu. Porovnej chybějící blok, chybný index, přerušený přenos, opakování a limity 30 000 000 000 B včetně starších verzí. Ověř SQLite, otisky, spuštění a nezávislý replay. Rozliš lokální test a skutečný vzdálený přenos. Bez samostatného pověření žádný upload, mazání ani práce s přístupovými údaji.

## 7 · Balíčky a hranice první pre-alphy

**Sol High ·** `acceptance/phase9-packages` z buuk. Pouze testovací matice v docs/coordination/packages. Srovnej #2044, #2059, #2064, #2066, #2067 a [#2107](https://github.com/Jasmetk0/squash-tour-beta/issues/2107) s Masterem 4.12 a 31.41. #2258 doložil matici 41 kritérií a inventuru. Nový povinný ATP rozsah 2000–2026 (27 W52 sezon); dva sousední ročníky, osm konaných Slamů, přesné W52 hranice, body, restart a S3 W1 jsou mezikrok. Připrav sdílené dobové modely a mapu výjimek s původem, bez vymýšlení nebo automatického schvalování; respektuj odloženou konfiguraci dle §25.6.2.  Doplň odmítnutí W58 importu do W52 bez zápisu, nezávislou variantu prázdného Runu a tři druhy exportu. U FIFA #2128 zachovej odhad versus doložený rok, u PSA #2102 syntetické vstupy. Zaznamenej spustitelné testy a chybějící důkazy. Žádná nová hromadná rešerše ani změny produkčních balíčků. Každý převod ATP vyžaduje souhlas s konkrétní edicí.

## 8 · Samostatný archiv

**Sol Medium až High ·** výhradně [squash-engine-archive](https://github.com/Jasmetk0/squash-engine-archive). Nahraď úvod pravidly jeho AGENTS.md, docs/MASTER.md a docs/COVERAGE.md. Žádný zápis ani spouštění akcí v hlavním projektu. Na `review/archive-22-on-21` prověř [#22](https://github.com/Jasmetk0/squash-engine-archive/pull/22) proti buuk c2984436 obsahující #21. Ověř na Linuxu a Windows čísla s desetinnou čárkou, duplicity, odmítnuté hodnoty, zachování starších měření a samostatnost kontextu. Vrať počet pozorovaných, uložených, obnovených a neznámých položek, bajty a náklady dotazů. Nepovažuj další nalezené hodnoty za důkaz zrychlení. Neaktivuj trezor ani nový plán.
