# Test Suite 2.2 · trvalé předání pro Radima a další Work

**15. prosince 2026. Uzavřený vývojový blok, dvacet samostatných Draft PR, žádný merge.** Výchozí a opakovaně ověřený [buuk](https://github.com/Jasmetk0/squash-tour-beta/commit/642e209574408af660c8c44713e6e6133812aad9) je `642e209574408af660c8c44713e6e6133812aad9`. Toto předání mění pouze dokumentaci a její důkazy. Žádné z dvaceti PR neupravuje produkční strom src. Politika výběru, nové triggery a případná integrace čekají na vlastníka. Nic zde neschvaluje vydání.

**Stav k 14:12 UTC.** U všech dvaceti implementačních hlav prošly Fast CI, CodeScene, SonarCloud a CodeQL. Samostatně zůstává červený ruční browser na #2224, vnitřní akceptace Calendar na #2239 a tři případy mimo kritickou matici na měřené verzi #2241. Na buuk selhal SonarCloud a na #2189 CodeScene. Ani jeden Draft tímto neoznačuji za připravený k začlenění.

| Rozhodnutí | Podklad |
| --- | --- |
| Zachovat 13 shardů | U 16 aktuálních backendových hlav byl medián 20:53,5. Pod 20 minutami byly 3 ze 16. Čtyři samostatné frontendové běhy jsou posuzovány odděleně. |
| Zachovat dlouhou kompatibilitu | W52, W61 a W80 prošly na #2225 za 29:51, 37:52 a 52:06 na úlohu. Návrh zúžení nemá potvrzenou historickou úsporu. |
| Posoudit izolované přínosy | Na 36 FIFA případech klesl lokální čas o 536,554 s. U 23 dekodérů klesl CPU o 69,17 %. Bez sčítání těchto úspor. |
| Zatím neuzavírat kvalitu celku | Na původním buuk doplňková lokální sada vykázala 2 619 průchodů, 25 selhání, 7 přeskočení a 43 neuzavřených ID. Žádné započítání oprav z jiných stromů. |

## Kde začít

| Potřeba | Dokument |
| --- | --- |
| Co bylo dokončeno a co čeká na schválení | [Mapa všech 20 PR v pořadí revize](handoff/final/PRS.md) |
| Který SHA opravdu prošel a co selhalo | [GitHub, Fast CI, CodeScene, SonarCloud a CodeQL](handoff/final/STATUS.md) |
| Splnění časových cílů, runner-minuty, CPU, RSS a odhady | [Výkonnostní bilance](handoff/final/COST.md) |
| Co má převzít vlastník runtime a co vyžaduje produktové rozhodnutí | [Otevřené problémy podle priority](handoff/final/ISSUES.md) |
| Která selhání se našla mimo kritickou matici | [Přesný rozsah, pokusy a neúplné skupiny](handoff/final/EXTENDED.md) |
| Jak zachovat práci před dalšími případnými PR | [Sedm oddělených rozdílů včetně nedokončeného W30](handoff/final/WIP.md) |
| Podklady pro automatické čtení | [Kontroly](handoff/final/github.json.gz), [překryvy cest](handoff/final/trees.json), [případy](handoff/final/extended.json.gz), [obsah archivovaných změn](handoff/final/wip/patches.json) |

[Návod na ověření předání a pět neaktivních experimentů](handoff/final/VERIFY.md) zahrnuje kontrolní součty, příkazy a omezení.

## Závěr auditu

Největší změnou je možnost doložit, **co se skutečně spustilo, na jakém vstupu, s jakými závěry a co zůstalo mimo běh**. Přibyly testy, které původní zelená sada potřebovala. Zachytily například cizí identitu úlohy v hybridním scénáři, změnu HEAD po Save, záměnu platných odpovědí po restartu a úspěšný výběr bez jediného spuštěného frontendového testu. Čísla pro jednotlivé pokusy, včetně neúspěšných, jsou v navázaných důkazech.

Výkonnostní cíle jsou splněny jen dílčím způsobem. #2216 dosáhl 19:33, ale ve své pětici skončil pod 20 minutami pouze dvakrát. Rychlejší příprava FIFA a čtení checkpointu mají párová měření. Dlouhé sezony zůstaly nad cílem, běžná kompletní akceptace pod 25 minut nebyla doložena. Nesčítat výsledky různých verzí. Žádná nová prokazatelná úspora účtovaných minut z vynechání legacy workflow nevznikla.

### Pokrytí, technologie a duplicity

[Zdrojová revize #2217](https://github.com/Jasmetk0/squash-tour-beta/blob/fd2062faaea1074a115c4304ff8a62291ae85c04/docs/diagnostics/test_suite22_overnight/inventory/SOURCE_REVIEW.md) pokrývá vymezený stav původních 1 465 testovacích a podpůrných souborů, 60 workflow a detailní druhé čtení 49 položek Gen II. Obsahuje 813 pytest modulů, 7 899 ID ve dvou kořenech, 4 171 případů Vitest a samostatné pomocné formy spouštění. [Doplnění historických kontrol](handoff/historical/README.md) sleduje i čtyři samostatné unittest případy.

* Hlavní role se překrývají. A má 11 položek, B 1 230, C 768, D 478, E 163 a F 423. **G má nulu.** Žádný celý testovací celek nesplnil podmínky bezpečného vyřazení.
* Z 49 detailně přezkoumaných případů Gen II tři skutečně spouštěly migraci. Žádný z těchto tří nebyl v původní množině 34 označených jako kritické. Tím roste význam specializovaných průchodů. Přímá migrace, samotné úložiště, kodek, dílčí komponenta a syntetická odpověď mají různou průkaznost.
* [Šest výslovně požadovaných modulů](https://github.com/Jasmetk0/squash-tour-beta/blob/fd2062faaea1074a115c4304ff8a62291ae85c04/docs/diagnostics/test_suite22_overnight/baseline/README.md) na #2192 dalo 83 ID a 198 výskytů v kontextech. U 69 ID se opakoval úspěšný příkaz, 41 bylo přímo vidět ve více výstupech. Tři rychlé Gen II případy byly i v kritickém shardu. Hlavní migrace a návrat do Gen I běžely samostatně a ve focused preflightu. Čtyři testy navíc běžely ve třech sestavených platformách. Dvacet čtyři konfigurací bezpečnosti, devět strukturních kontrol prohlížeče, tři kontroly integrity výsledku, jeden líný generátor a dvacet osm slotových scénářů mají různé kontexty, pořadí nebo cíle.
* Skutečné zbytečné opakování se podařilo prokázat uvnitř některých příprav. U samostatných jobů chybí důkaz stejné důvěry, prostředí či role. I identická kontrola může chránit před spuštěním drahé práce. Odebrání prvního spotřebitele může přesunout celý setup na další test. Žádný dřívější úspěch nebyl použit ke schválení jiného SHA.

### Výběr a rychlost

* [#2223](https://github.com/Jasmetk0/squash-tour-beta/pull/2223) zachovává plnou původní kritickou kolekci i u smíšeného PR. Nejistá cesta vede k širokému výběru, rozbitý důkaz k neúspěchu. Doplňuje vazby na rodiče, podtesty, skutečné fixtures a fáze pěti plánovaných přeskočení. [#2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229) ověřuje, že frontend vykonal správný příkaz i při chybě výpočtu rozdílu. [#2224](https://github.com/Jasmetk0/squash-tour-beta/pull/2224) doplňuje chybějící cesty helperů. Tyto změny mohou náklady zvýšit.
* [Studie shardů](handoff/scheduling/README.md) vychází z 24 úplných matic, 360 archivů, 312 shardů, 13 812 pozorování modulů a 124 740 výsledků. Doporučuji zachovat třináct shardů. [Jiný řez přes hlavy PR](handoff/hosted/README.md) obsahuje samostatnou kontrolu 240 archivů včetně #2192. Tyto řezy se překrývají. Novější doplněk pro #2241 je oddělený.
* [Saved v2, přechod přes L2 a výběr](https://github.com/Jasmetk0/squash-tour-beta/blob/fd2062faaea1074a115c4304ff8a62291ae85c04/docs/diagnostics/test_suite22_overnight/legacy/README.md). U #2192 glob zasáhl změnu izolace databází, ale ve stejném PR se změnil i produkční kód skutečně vykonaný v tomto scénáři. Ze 118 historických diffů žádný nesplnil všechny podmínky bezpečného zúžení. Ponechat W52, W61 a W80 i možnost úplného ručního běhu. Šest starších Hybrid filtrů a ruční Full Test Suite existovaly již na bázi.

### Gen II, Phase 8 a paralelní práce

[#2221](https://github.com/Jasmetk0/squash-tour-beta/pull/2221) doplňuje samostatný důkaz společných sportovních a produktových pravidel na obou skutečných runtimech. Patří sem souslednost W4 až W6 a S2 W1, pořadí a návaznost žebříčku, Save, restart, Restore a opakované zveřejnění. Projevilo se i odmítání neplatných příkazů. Nejde o přesun vlastnictví důkazu formátu. Gen I s `saved_v2.rope.1` zůstává pro běžný Admin, existující kariéry, zdroj migrace, historii a návrat. L5 má `g2.ledger.l5.v1`, dědí z L2Runtime a přechod může používat meziformát L2.

1. [#2193](https://github.com/Jasmetk0/squash-tour-beta/pull/2193) zachoval několik nových kontrol, ale vypustil tři potřebná nezávislá čtení v konkrétních poruchových scénářích. [#2225](https://github.com/Jasmetk0/squash-tour-beta/pull/2225) obsahuje jeho commit a opravu. Vybrat jednu výslednou historii, samostatný #2193 nepřidávat. [#2195](https://github.com/Jasmetk0/squash-tour-beta/pull/2195) mění produkční kopírování a patří hlavnímu Worku. [Tři délky obou hlav, timeout a opakování](handoff/migrations/README.md) jsou doloženy samostatně. #2195 dosud nemá důkaz současně s upraveným #2225.
2. [#2189](https://github.com/Jasmetk0/squash-tour-beta/pull/2189) je základ většiny návrhů Phase 8, nikoli budoucí buuk schválený vlastníkem. [#2194](https://github.com/Jasmetk0/squash-tour-beta/pull/2194) stojí nad #2189, [#2207](https://github.com/Jasmetk0/squash-tour-beta/pull/2207) nad #2194. [Vlastní společná kontrola](handoff/parallel/field/reference/README.md) na lokálním stromu `ffba8eb627983e20829d9c0886c8708c234b84fa` má 454/454 včetně 273 dříve vybraných ID. Zahrnuje starší testovací rozdíly, přesné vstupy jsou uvedeny u výsledku. Není to současná kombinace všech PR ani osvědčení úložiště nebo Drive.
3. [Poslední přečtené předání Phase 8](https://github.com/Jasmetk0/squash-tour-beta/blob/e0c4993e41af2398141194e694303c15ccf0d2ef/docs/diagnostics/gen2_phase8/README.md) je od druhého Worku. Jeho [běh 49498740815](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498740815/job/152383451892) na stromu `c2e71cd8385af04333ff938f872b80f5f4f79861` doložil 26 návrhů, 1 000 hráčů, 80 edic a obnovu do S2 W2. [Samostatný běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49498049776/job/152381068118) má 684 testů backendu, 12 klienta a sestavení webu. [W61 u #2230](https://github.com/Jasmetk0/squash-tour-beta/blob/e0c4993e41af2398141194e694303c15ccf0d2ef/docs/diagnostics/gen2_phase8/w61.md) na odlišném páru zkrátil čekání a kontrolu historie po Save ze 108,831 na 47,170 s. Tyto výsledky připisuji Phase 8 a odděluji od Test Suite 2.2.
4. Výchozí dokumenty jsou [#2177](https://github.com/Jasmetk0/squash-tour-beta/tree/038348c85d13369fbbd9b2c5f1c0adb5c29e003b/docs/diagnostics/gen2_phase7) a [#2191](https://github.com/Jasmetk0/squash-tour-beta/blob/81548c45d1650e551aea5a1be91559d00361038b/docs/GEN2_DEVELOPMENT_ROADMAP.md). [Mapa paralelních diffů a neaktivní návrh pro úložiště](handoff/parallel/README.md) je historický řez. Pro novou práci použít nejdřív aktualizovanou tabulku SHA.

## Jak bezpečně navázat

1. Začít aktuálními AGENTS.md, CURRENT_STATE.md, Masterem, pravidly pre-alpha a compliance. Znovu načíst buuk, jednotlivé hlavy i předmětné základní větve a jejich kontroly. Odlišit číslo PR, head, syntetický checkout CI a strom. Změnu kteréhokoli vstupu promítnout do nového protokolu.
2. Uzavřít s vlastníkem kritické nálezy. Projít [pořadí PR](handoff/final/PRS.md) po skupinách v samostatném lokálním checkoutu. První nezávislé návrhy pro revizi jsou inventář, importy, životní cyklus a FIFA. U všech tříd odlišit opravu testu od chybějící funkce enginu. #2190 a #2241 prozatím odložit.
3. Nad stabilním kandidátem provést skutečnou kolekci bez shardů, přesné srovnání původních ID, značek, fixtures, negativních očekávání, povolených přeskočení a disjunktního sjednocení všech 13 shardů. Samostatně zkontrolovat změny produkce, samotných testů, smíšené PR, závislosti a chybějící historii. Selhání výběru nesmí splnit gate. Znovu ověřit úplný Vitest i sestavení na aktuálním řešení. [Dřívějších 4 245/4 245](handoff/frontend/README.md) platí pro uvedený starší strom.
4. Spustit skutečné scénáře vyžadované změnou na jediném konečném SHA. Patří sem zejména Saved v2 a Native, cílený browser po #2226 s #2224, interní Gen II a hybridní platformy, W52, Calendar včetně vlastního verdiktu a aktuální akceptace Phase 8. Před interním vydáním platí plný ruční režim včetně samostatných dlouhých sezon, restartů a cílových Windows. Při červené, přeskočené či čekající požadované kontrole nepředkládat výsledek jako připravený.
5. Závěrečné porovnání spotřeby udělat na stejných vstupech a v odpovídajících prostředích. V aktuálním bloku neproběhlo kompletní CI všech dvaceti návrhů dohromady. Žádný průchod nebo náklad z tohoto předání nepřebírat jako výsledek nové integrace.

Předání uchovává i dřívější ověřovače a historické skripty včetně jejich omezení. Nejsou novou politikou repozitáře. Uváděné cesty bez konkrétního odkazu jsou relativní ke kořeni příslušného doloženého checkoutu. Nepředávají se soukromé pracovní databáze, archivy kariér ani přístupové údaje.
