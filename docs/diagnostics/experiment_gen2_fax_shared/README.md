# EXPERIMENT — DO NOT MERGE | Gen II-L5 FAX, W20 ve sdíleném procesu

[Draft #2142](https://github.com/Jasmetk0/squash-tour-beta/pull/2142) navazuje na [#2139](https://github.com/Jasmetk0/squash-tour-beta/pull/2139). Cílem je rychlejší otevření Save se všemi 86 zápasy W20, 1 040 hráči a Edicemi 026 a 027, bez zásahu do nastavení GC sdíleného procesu.

**Ve sdíleném procesu se zkrátilo otevření před publikací z 18,581 na 11,116 s (−40,2 %).** Při dvou současných čteních klesl průměrný čas do dokončení obou z 38,485 na 23,769 s (−38,2 %). Samostatný proces s odloženým GC dosáhl v hlavní řadě 7,071 s. **Cíle pod šest sekund se nepodařilo dosáhnout.**

## Co se změnilo

1. **Žádné změny GC ve sdíleném režimu.** [L5](../../../src/beta_engine/experiment_gen2/runtime_l5.py) si při vzniku instance zapamatuje `G2_FAX_SHARED=1`. I když otevírá první a zatím jediné vlákno, žádné dočasné `gc.disable()` se neprovádí. V [L2](../../../src/beta_engine/experiment_gen2/runtime_l2.py) instance vynechá i zděděné `gc.collect()/freeze()` po kroku a `unfreeze()` při zavření. K‑23 při čistém otevření používá přímo runtime a lokální kontext validace. Nepotřebuje během čtení měnit funkce v celém procesu.
2. **Plán losu v rámci jednoho slotu.** Při přísném čtení přes [diskriminátor událostí](../../../src/beta_engine/experiment_gen2/fax_open.py) obdrží [validátor slotu](../../../src/beta_engine/domain/tournaments/calendar_global_slots.py) značku. Ověřený plán uchová jen na dobu daného volání a jen pro tutéž živou autoritu. Vstup nemůže dodat plán. Každý uzel musí stále odpovídat indexem, ID zápasu, seedem i Saved revizí. Při dalším načtení, jiné autoritě i ruční validaci se plán znovu ověří. Při výpočtu otisku snapshotu se původní ověřená n‑tice 57 dvojic atributů každého hráče zakóduje přímo. Stejná pole JSON tak vzniknou bez 59 280 dočasných seznamů na jeden slot.
3. **Volitelné porovnání bajtů K‑24.** [Python](../../../src/beta_engine/experiment_gen2/fax_canonical.py) předá [lokálnímu modulu pro CPython 3.11](../../../src/beta_engine/experiment_gen2/fax_canonical.cpp) až kompaktní výstup validovaného modelu Pydantic. Seřadí klíče a desetinná čísla formátuje přes stejné rozhraní CPython jako standardní JSON. Bajty Save slouží pouze k porovnání. Přesná shoda včetně opětovného ověření SHA‑256 dovolí předat původní text do K‑24 bez druhého velkého Python stromu. Při rozdílu, nepodporované reprezentaci, nejednoznačném `null` nebo chybějícím sestavení provede L5 původní kanonické kódování i kontrolu otisku. Není zavedena cache dat mezi otevřeními. Odkaz na zdrojové texty se uvolní i při výjimce.
4. Výchozí režim, pravidla, výsledky, formát a zápis zůstaly zachované. Stále platí rozsah do W21. Nejde o schválení kontraktu pro produkční použití. Pro zrychlené dekódování se vyžaduje označený L5 FAX, K‑27, V4, W21 a sémantické otevření. Příznak sdíleného hostitele samostatně zakáže správu haldy L5 i při dalších operacích.

## Měření

**A ve sdíleném procesu** je skutečný checkout `2035ec678adc26ca5401f1f84fce1ec18f691803` s `G2_FAX_OPEN=1`. **B** je `a743590466534fad32e578a17b09361befd8f7b2` s `G2_FAX_OPEN=1 G2_FAX_SHARED=1 G2_FAX_NATIVE=1`. Obě varianty mají další živé čekající vlákno a `G2_GC_FREEZE=0`, aby ani starší A nemrazila haldu jiného vlákna. Testy souběhu s kontrolou volání GC naopak používají výchozí politiku včetně povoleného zmrazení v L5, takže by chybný zásah odhalily.

Každý pokus [ovladače](../../../scripts/experiment_gen2_fax_open_bench.py) spustil nový proces. A/B/B/A běželo postupně nad čerstvými kopiemi stejných [záloh SQLite z #2139](../experiment_gen2_fax_open/fixtures.json). Začátek W20, před slotem 8, před publikací a W21 jsou revize 123, 131, 134 a 135. SHA‑256 před publikací je `a6928cdf23a8a909904516cdd8dc62da445071bcfd6a46ca3bafc5b0bd98b9a5`. Ověřena shoda zdroje, počtu hráčů, zápasů, kořene, Tour a checkpointu. Kopírování a start interpretu jsou mimo čas otevření. Začíná se těsně před vytvořením `_Driver` a končí jeho návratem stejně jako v #2139. Cache disku se nemaže.

AMD EPYC 9V45, kvóta 4 CPU a 16 GiB. Hlavní série na logickém CPU 4. Během části měření běžela i kontrola správnosti na CPU 0–2 téhož stroje. Paměť, disk a část systémových prostředků sdílejí. Jednotlivé série nemají stejnou zátěž na pozadí. Předběžná měření byla bez explicitní afinity. Poslední opakování na `65386540a93dff0c860660bc6d03004829cde109` běželo po skončení průchodu W14–W21, bez souběžné lokální zkoušky. Režimy off-gc, recheck a solo-isolate se měřily na tomto posledním kódu. Porovnání K‑24 v samostatném procesu používá stejnou revizi v obou ramenech.

Výchozí stav repozitáře byl ověřen vůči `buuk` na `423242eaa1f41991f7365f48de759251e5da34aa`, pokynům v `AGENTS.md` a [testovací politice](../../PRE_ALPHA_TEST_POLICY.md). Jde o cílený experiment. Úplná sada pro interní vydání se nespouštěla.

V tabulkách čas znamená sekundy. CPU je čas procesu. RSS je nejvyšší dosud dosažená hodnota v KiB. U průměrů jsou dvě pozorování na variantu a bod. U RSS uvádíme vyšší z obou špiček. Z hodnot nelze odvodit garantovanou latenci.

| Bod nebo řada | Open A | Open B | Úspora | CPU A | CPU B | RSS A | RSS B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Začátek W20 | 2,744 | 2,463 | 10,2 % | 2,737 | 2,458 | 338 276 | 337 220 |
| Před slotem 8 | 16,126 | 11,039 | 31,5 % | 16,093 | 11,036 | 920 264 | 956 472 |
| Před publikací | 18,581 | 11,116 | 40,2 % | 18,569 | 11,107 | 942 600 | 972 872 |
| W21 | 3,138 | 2,537 | 19,1 % | 3,134 | 2,525 | 331 856 | 330 860 |
| Samostatný proces | 8,995 | 7,071 | 21,4 % | 8,989 | 7,057 | 942 476 | 975 452 |
| Opakování po opravě L4 | 18,565 | 10,869 | 41,5 % | 18,523 | 10,853 | 942 636 | 972 408 |

### Následující příkaz a Save

Po úvodu W20 se hraje první zápas, po slotu 7 následuje poslední slot a po potvrzení obou výsledků přichází publikace do W21. Akce měří `driver.step` včetně Preview, potvrzení a Execute. Čistý Save měří `rt.save`. Celkem zahrnuje otevření, kontrolu identity, akci a Save. Špička RSS procesu navíc zahrnuje jeho ukončení. W21 se pouze otevře. Po každé stejné operaci jsou soubory v rámci čtveřice bajtově shodné a následný kořen odpovídá #2136.

| Bod nebo řada | Akce A | Akce B | Save A | Save B | Celkem A | Celkem B | RSS A | RSS B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Začátek W20 | 2,543 | 3,041 | 0,040 | 0,043 | 5,327 | 5,547 | 353 148 | 354 028 |
| Před slotem 8 | 8,359 | 7,955 | 0,043 | 0,044 | 24,529 | 19,038 | 1 052 548 | 1 033 040 |
| Před publikací | 13,311 | 14,744 | 0,300 | 0,300 | 32,192 | 26,161 | 1 055 000 | 1 051 376 |
| Samostatný proces | 6,676 | 6,854 | 0,401 | 0,320 | 16,073 | 14,245 | 1 061 632 | 1 051 048 |
| Opakování po opravě L4 | 13,633 | 14,326 | 0,300 | 0,302 | 32,498 | 25,497 | 1 056 168 | 1 051 728 |

Před publikací trval navazující Preview s Execute v průměru o 1,433 s déle. Samotný Save zůstal kolem 0,30 s. Úspora od začátku otevření až po dokončení Save tedy činí 6,031 s (18,7 %). Při otevření bylo potřeba o 29,6 MiB více paměti. Špička za celý proces vyšla o 3,5 MiB níže. Po skončení souběžné zkoušky W14–W21 se výhoda zopakovala na opraveném kódu. Otevření kleslo z 18,565 na 10,869 s (−41,5 %) a čas po Save z 32,498 na 25,497 s (−21,5 %). Na začátku W20 první krok včetně uložení mírně zpomalil, z 5,327 na 5,547 s.

### Co přinesly jednotlivé části

- `off` je původní cesta bez #2139. `decode` je pouze přímé dekódování, `gc` pouze odložení cyklického GC, `both` kombinace z #2139. Tyto experimenty probíhají v samostatných procesech bez dalšího vlákna.
- `thread` je sdílená kontrola #2139, `shared` nová varianta bez nativního modulu a `native` sdílená varianta s ním. V řadě plan se ještě neoptimalizovaly dvojice atributů.
- `standalone` je samostatný proces s oběma částmi #2139 a lokálním plánem. V pilotní řadě solo ještě chybí optimalizace atributů. V řadě solo-isolate ji mají obě varianty, režim `solo` navíc zapíná nativní porovnání. Jen tyto samostatné varianty a příslušné izolované kontroly mohou používat odklad GC z #2139.
- Historických 8,48 s z #2139 bylo naměřeno v samostatném procesu. Pro výpočet úspor používáme A ze stejné čtveřice.

| Měření | A | B | 1A | 2B | 3B | 4A | Úspora |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Dekódování | off | decode | 17,749 | 15,575 | 16,134 | 17,513 | 10,1 % |
| GC a kombinace (pilot) | gc | both | 9,518 | 8,978 | 8,950 | 9,175 | 4,1 % |
| Kombinace | off | both | 17,184 | 8,906 | 8,508 | 17,573 | 49,9 % |
| Plán ve vláknech | thread | shared | 17,455 | 15,580 | 15,126 | 17,635 | 12,5 % |
| Plán samostatně | both | standalone | 8,302 | 6,624 | 6,979 | 8,721 | 20,1 % |
| Začátek W20 | thread | native | 2,663 | 2,241 | 2,685 | 2,825 | 10,2 % |
| Před slotem 8 | thread | native | 15,981 | 10,755 | 11,323 | 16,271 | 31,5 % |
| Před publikací | thread | native | 19,799 | 11,029 | 11,203 | 17,363 | 40,2 % |
| W21 | thread | native | 3,097 | 2,626 | 2,448 | 3,179 | 19,1 % |
| Samostatný proces | both | solo | 9,550 | 7,247 | 6,896 | 8,440 | 21,4 % |
| GC s kontrolou bajtů | gc | both | 9,259 | 8,713 | 8,897 | 9,056 | 3,8 % |
| Porovnání K‑24 | shared | native | 13,227 | 11,572 | 10,929 | 14,898 | 20,0 % |
| Samotné GC po opravě | off | gc | 16,766 | 8,862 | 8,665 | 17,076 | 48,2 % |
| Opakování po opravě L4 | thread | native | 19,876 | 11,242 | 10,496 | 17,253 | 41,5 % |
| K‑24 samostatně | standalone | solo | 7,152 | 6,825 | 6,675 | 6,658 | 2,2 % |

Rychlé dekódování samo snížilo čas o 10,1 %, odklad GC samostatně o 48,2 % a jejich kombinace o 49,9 %. Jde o nezávislé čtveřice. Při zapnutém odkladu GC má dekódování menší přínos. Bez vytvoření druhého stromu odpadne i část práce pro GC. V řadě compact-final přidalo nativní porovnání ke sdílenému plánu a práci s atributy dalších 20,0 % (14,062 → 11,251 s). V samostatném procesu s odloženým GC byl rozdíl při přidání stejného modulu jen 2,2 % (6,905 → 6,750 s). Pokusy se překrývají rozsahem časů a špička RSS vzrostla z 942 232 na 974 332 KiB. Zde další přínos modulu není přesvědčivý.

### Zbývající čas

Deset procesů se zapnutým `cProfile` a pozorováním GC slouží k vysvětlení nákladů. Časy jsou včetně vnořených volání, GC se překrývá s časy funkcí. Profilování samo prodlužuje měření. [Surové profily](profile.jsonl) jsou oddělené od [časových pokusů](runs.jsonl).

| Řada | Režim | Open | GC | Počet GC 0/1/2 | Dekódování checkpointu | Počet plánů | Plány | K‑24 | Kontroly výměn |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| component-profile | decode | 18,139 | 7,631 | 7121/647/29 | 12,058 | 282 | 3,392 | 1,644 | 5 068 |
| component-profile | both | 11,299 | 1,084 | 6/0/1 | 6,809 | 282 | 3,376 | 1,504 | 5 068 |
| plan-profile | thread | 21,285 | 10,271 | 7128/648/16 | 12,528 | 282 | 3,481 | 4,035 | 5 068 |
| plan-profile | shared | 16,863 | 9,174 | 6564/597/15 | 9,453 | 39 | 0,484 | 5,318 | 5 068 |
| native-profile | thread | 20,576 | 9,685 | 7128/648/16 | 12,099 | 282 | 3,369 | 3,990 | 5 068 |
| native-profile | native | 12,772 | 5,330 | 4459/405/11 | 7,897 | 39 | 0,970 | 2,901 | 5 068 |
| shared-profile | thread | 20,602 | 10,083 | 7128/648/16 | 11,793 | 282 | 3,335 | 4,115 | 5 068 |
| shared-profile | native | 12,919 | 5,439 | 4136/376/11 | 8,155 | 39 | 0,865 | 1,531 | 5 068 |
| solo-profile | both | 12,219 | 1,153 | 6/0/1 | 7,499 | 282 | 3,662 | 1,521 | 5 068 |
| solo-profile | solo | 8,577 | 1,123 | 6/0/1 | 3,905 | 39 | 0,497 | 1,557 | 5 068 |

Ve sdíleném profilu klesla doba GC z 10,083 na 5,439 s a čas K‑24 ze 4,115 na 1,531 s. Z 282 původních výpočtů plánu připadalo po 86 na přímou kontrolu slotu, ID zápasu a seed. Tyto tři skupiny nyní používají dohromady 15 výpočtů, nezávislé kontroly zdrojů (20) a FAX (4) zůstávají. Obě varianty četly 707 objektů a 126 691 888 bajtů. Počet 5 068 volání `validate_event` se týká načítaného stavu včetně výchozího obsahu, nikoli součtu výměn v celé historii.

Kontrola samostatného procesu #2139 trvala v novém instrumentovaném měření 12,22 s. Dekódování checkpointu trvalo 7,50 s, z toho sestavování plánů 3,66 s. K‑24 zabralo 1,52 s a úplný GC 1,15 s. Po optimalizaci se v tomto profilu zkrátil výpočet plánů na 0,50 s a celé dekódování na 3,90 s. Čas K‑24 zůstal 1,56 s. Nativní porovnání má největší smysl tam, kde vytvoření velkých dočasných stromů spouští další kolekce GC.

## Dva čtenáři v jednom procesu

[Test souběhu](../../../scripts/experiment_gen2_fax_shared_check.py) zastaví oba čtenáře u bariéry v `_decode_cp`. Každý čte vlastní SQLite, otevřenou ve svém vlákně. Sleduje volání funkcí `gc.enable`, `disable`, `freeze`, `unfreeze`, `set_threshold` a `set_debug` přes `sys.setprofile` v otevírajícím vlákně. Před otevřením, při vstupu do dekódování a po uzavření porovnává stav GC a počet zmrazených objektů. Před a po ověřuje také callbacky. Varianta s pozdějším vznikem vlákna vstupuje do otevírání s jediným hlavním vláknem a teprve při dekódování založí další, které přečte nastavení GC.

[Začátek W20](start.json) byl prvotní test na `064f9a655cd28939b63c5565907c6ca495bce06e`. V [plné W20](concurrent.json) na B neměnil GC žádný ze dvou souběžných čtenářů. Totéž platí pro čtenáře s později založeným vláknem, při chybějícím objektu a při původně vypnutém GC včetně výjimky. Testovací kód změnil politiku jen mimo sledovaný úsek v posledním scénáři. Všechny správné kopie skončily na kořeni `c9918a2ac75de6020db464d4bd20692524387000b70976eb3421a85aa4eb4ea8`. Všech osm slotů se ověřilo nativně. Při testu pozdějšího vzniku vlákna se porovnaly všechny události také původním kodérem a všechny otisky hráčských snapshotů oběma způsoby. Ze strany enginu žádný zápis, po rollbacku poškození stále shodný soubor.

[Čas dvojice bez profileru](pair.jsonl) se měří zvlášť. [Dva čtenáři](../../../scripts/experiment_gen2_fax_pair_bench.py) v každém novém procesu startují z bariéry po otevření dvou SQLite spojení na samostatných kopiích. Oba musí dokončit `L5Runtime.open` a držet obě načtené instance, než je začnou kontrolovat a zavírat. Čas a CPU v prvních sloupcích pokrývají interval mezi bariérami. RSS je společná špička procesu do druhé bariéry. Vlákna sdílejí GIL i GC. Jejich doby otevření nelze sčítat.

| Pokus | Dvojice (s) | CPU (s) | RSS (KiB) | Čtenář 1 (s) | Čtenář 2 (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1A | 40,040 | 40,709 | 1 744 072 | 37,434 | 40,040 |
| 2B | 23,704 | 24,263 | 1 773 560 | 23,704 | 23,685 |
| 3B | 23,834 | 24,388 | 1 785 056 | 23,783 | 23,834 |
| 4A | 36,929 | 37,582 | 1 752 896 | 36,929 | 36,919 |

Čas do dokončení obou otevření klesl v průměru z 38,485 na 23,769 s (−38,2 %). CPU dvojice klesl z 39,146 na 24,325 s. Vyšší ze dvou špiček RSS stoupla z 1 752 896 na 1 785 056 KiB. Jde o čas obou současných čtení ve stejném procesu, na CPU 3 a 4. První pokus a část druhého se překrývaly se závěrem auditu a negativními kontrolami na jiném jádře.

## Úplnost a negativní kontroly

- [Ověření po jednotlivých fázích](equivalence.json) proti [#2136](../experiment_gen2_fax_w21/reports.json) na B. Po vyloučení údajů o čase a paměti jsou všechna pole 23 fází shodná včetně 21 Save a restartů. Průchod se 4 workery porovnal 85 zápasů také sériově, první zápas byl samostatný. Úplný sériový replay z migrace W2 bez kotvy prošel všemi 171 kroky přes 125 revizí za 215,59865 s. SQLite `integrity_check` vrátil `ok`, žádné chyby cizích klíčů a žádné pracovní zápisy. Testy W14–W21 prošly za 718,99 s. Pro orientaci trval původní replay #2139 se zmrazováním haldy 117,15 s. Delší čas je varování pro navazující operace. Změnu latence replay nelze přesně vyčíslit z těchto dvou nepárovaných běhů.
- Shodný [archiv 313 zápasů](../experiment_gen2_fax_w21/matches.jsonl) včetně hráčů, seedů, skóre a 17 360 výměn. Tři úvodní zápasy patří do vstupního Saved. Export má SHA‑256 `e6a5e86589eb20544164c09a97f172aaeb5867dc80c9da944233c80d9eccd1d4`. 44 přímých účastníků podle závazné W14 včetně deseti změn. W21 má stejných 88 výsledků a 19 886 bodů.
- [Nezávislá kontrola na poslední revizi kódu](rechecked.json) potvrdila otisk publikace `b62790142af6e9f21105b1fc4e0241e942cd5aab8f392a66a4c47a7ea693990c`, checkpoint `08eeef982dfaf36fcfe43e9a74dbd81f3c5f5fad2464f4dbd359d600e76ec8e0`, kořen `923bdd239f663453d07e4762ebd4b045b204be0b88d70d636475612fa8498efb`, stejný soubor zápasů a bajtově shodnou databázi SQLite `1f0f54bacb17b6c55fd725b6c4ced4d4de212bd51d4538e7318fc80d7a4beacd`.
- [Změněný seed, odstraněné výměny, cizí verze a opakovaný klíč](final-negative.json) byly odmítnuty i po přepočtu vnějších otisků, akumulátoru a kořene. Sedm [kontrol otevření W21](../experiment_gen2_fax_w21/cold.json) se shoduje včetně otisků vstupu a důvodů odmítnutí. Výsledky 42 záporných kontrol jednotlivých fází jsou v důkazu shody. Žádné vypnutí validačních pravidel.
- **Opravené chyby při vývoji.** Diagnostická volba `gc` nejprve použila starý dekodér včetně jeho chování při stejných duplicitních klíčích. Nově zachovává přísnou kontrolu původních bajtů i bez rychlého dekódování. [Samostatný test](gc-rejection.json) potvrzuje odmítnutí po přepočtu vnější autority. V režimu sdíleného procesu má přednost přímé dekódování. U lehkého přehrávače L4, který nevolá konstruktor L2, jsem při kontrole staré cesty reprodukoval `AttributeError` při zavření. Výchozí volba správy haldy nyní patří třídě L2. L5 si ji nadále přepíše na instanci. Toto je jediný rozdíl v runtime mezi B a `65386540a93dff0c860660bc6d03004829cde109`, kde prošlo 71 cílených testů včetně regresního testu L4. Při chybějícím sestavení se nativní testy v CI přeskočí, místní běh proběhl se sestaveným modulem.
- **Odmítnuté průzkumné pokusy.** V samostatných diagnostických otevřeních vyšlo 14,77 s s lokálním plánem, 15,22 s po sdílení stejných n‑tic atributů, 14,84 s při dřívějším ověření bajtů a 14,36 s po změně pořadí dekódování. Kódování menších bloků trvalo 15,10 s. Při dočasném zabalení už validovaných logů na úrovni jednotlivých zápasů klesla špička na 598 476 KiB, otevření trvalo 14,27 s a pozdější akce byla nucena znovu načíst všech 86 výsledků za 18,41 s včetně příkazu. Žádná z těchto úprav se nepoužívá. Orientační pokusy nejsou započítány do srovnání A/B/B/A.

## Doporučení a omezení

Ponechat za příznaky. Ve sdíleném procesu se zrychlilo otevření i celý úsek po Save před publikací. Na sdíleném hostiteli vždy výslovně použít `G2_FAX_SHARED=1`. Režim #2139 s dočasným vypnutím GC je určen pouze pro samostatný proces. Modul C++ vyžaduje místní sestavení a v průběhu porovnání drží GIL. Není součástí produkčního sestavení. Ověřen je souběh **čistých čtení** dvou kopií. Obnova nepotvrzeného žurnálu může spouštět Execute. Zděděné operace zápisu stále používají dočasné zásahy do funkcí v procesu pod zámkem. Zde se nedokládá bezpečnost souběžných zápisů, obsluhy více klientů serveru ani čtení stejného souboru při zápisu.

Další užitečný pokus by měl rozlišit, kolik skenované haldy tvoří záznamy fyzického stavu hráčů, kontrolních segmentů a výměn. Kritériem je i následný krok až po Save. Oddálení tvorby objektů, které publikace hned znovu vyžádá, se v tomto testu neosvědčilo.

## Všechny časy před publikací

[Řádky jednotlivých procesů](runs.jsonl) obsahují také CPU samotné akce i uložení, RSS, čítače objektů, identitu revizí, příznaky a otisky. Samostatná řada kontroluje i předchozí slot, začátek W20 a W21.

| Řada | Pokus | Open | CPU otevření | RSS po otevření | Akce | Save | Celkem |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| off-decode | 1A | 17,749 | 17,739 | 939 668 | 6,560 | 0,309 | 24,617 |
| off-decode | 2B | 15,575 | 15,555 | 942 104 | 7,781 | 0,365 | 23,721 |
| off-decode | 3B | 16,134 | 16,117 | 942 344 | 6,873 | 0,313 | 23,320 |
| off-decode | 4A | 17,513 | 17,474 | 935 448 | 7,070 | 0,345 | 24,929 |
| gc-both | 1A | 9,518 | 9,508 | 941 192 | 7,062 | 0,318 | 16,898 |
| gc-both | 2B | 8,978 | 8,969 | 936 868 | 6,674 | 0,319 | 15,972 |
| gc-both | 3B | 8,950 | 8,937 | 942 168 | 6,896 | 0,333 | 16,179 |
| gc-both | 4A | 9,175 | 9,158 | 941 180 | 6,395 | 0,305 | 15,875 |
| off-both | 1A | 17,184 | 17,166 | 940 784 | 6,977 | 0,317 | 24,478 |
| off-both | 2B | 8,906 | 8,886 | 942 304 | 6,524 | 0,301 | 15,731 |
| off-both | 3B | 8,508 | 8,498 | 942 424 | 6,502 | 0,332 | 15,342 |
| off-both | 4A | 17,573 | 17,552 | 940 856 | 7,017 | 0,312 | 24,902 |
| plan | 1A | 17,455 | 17,434 | 943 612 | 13,957 | 0,311 | 31,724 |
| plan | 2B | 15,580 | 15,564 | 943 344 | 14,104 | 0,291 | 29,974 |
| plan | 3B | 15,126 | 15,115 | 936 500 | 13,947 | 0,298 | 29,371 |
| plan | 4A | 17,635 | 17,612 | 942 108 | 13,205 | 0,299 | 31,139 |
| solo | 1A | 8,302 | 8,295 | 942 432 | 6,338 | 0,310 | 14,950 |
| solo | 2B | 6,624 | 6,617 | 937 288 | 6,248 | 0,298 | 13,171 |
| solo | 3B | 6,979 | 6,960 | 942 156 | 6,716 | 0,356 | 14,052 |
| solo | 4A | 8,721 | 8,704 | 942 472 | 6,688 | 0,341 | 15,751 |
| shared-final | 1A | 19,799 | 19,778 | 942 600 | 13,425 | 0,303 | 33,527 |
| shared-final | 2B | 11,029 | 11,026 | 972 872 | 15,251 | 0,304 | 26,584 |
| shared-final | 3B | 11,203 | 11,188 | 972 564 | 14,238 | 0,296 | 25,738 |
| shared-final | 4A | 17,363 | 17,359 | 942 384 | 13,196 | 0,297 | 30,856 |
| solo-final | 1A | 9,550 | 9,544 | 942 476 | 6,718 | 0,482 | 16,750 |
| solo-final | 2B | 7,247 | 7,226 | 973 344 | 7,044 | 0,327 | 14,618 |
| solo-final | 3B | 6,896 | 6,889 | 975 452 | 6,663 | 0,313 | 13,872 |
| solo-final | 4A | 8,440 | 8,434 | 936 944 | 6,635 | 0,321 | 15,395 |
| gc-final | 1A | 9,259 | 9,258 | 941 224 | 6,691 | 0,305 | 16,255 |
| gc-final | 2B | 8,713 | 8,690 | 942 500 | 6,644 | 0,313 | 15,670 |
| gc-final | 3B | 8,897 | 8,881 | 942 468 | 6,819 | 0,314 | 16,030 |
| gc-final | 4A | 9,056 | 9,032 | 935 656 | 6,569 | 0,335 | 15,959 |
| compact-final | 1A | 13,227 | 13,218 | 942 288 | 14,593 | 0,342 | 28,161 |
| compact-final | 2B | 11,572 | 11,540 | 972 712 | 14,575 | 0,345 | 26,492 |
| compact-final | 3B | 10,929 | 10,914 | 971 884 | 14,269 | 0,295 | 25,493 |
| compact-final | 4A | 14,898 | 14,879 | 942 272 | 15,036 | 0,310 | 30,243 |
| off-gc | 1A | 16,766 | 16,736 | 941 140 | 6,450 | 0,383 | 23,599 |
| off-gc | 2B | 8,862 | 8,836 | 941 216 | 6,426 | 0,300 | 15,588 |
| off-gc | 3B | 8,665 | 8,654 | 941 208 | 6,646 | 0,328 | 15,640 |
| off-gc | 4A | 17,076 | 17,043 | 941 332 | 6,835 | 0,316 | 24,226 |
| recheck | 1A | 19,876 | 19,843 | 941 308 | 14,060 | 0,306 | 34,243 |
| recheck | 2B | 11,242 | 11,226 | 972 408 | 14,505 | 0,299 | 26,047 |
| recheck | 3B | 10,496 | 10,480 | 952 500 | 14,147 | 0,305 | 24,948 |
| recheck | 4A | 17,253 | 17,204 | 942 636 | 13,206 | 0,295 | 30,754 |
| solo-isolate | 1A | 7,152 | 7,121 | 942 232 | 6,323 | 0,311 | 13,786 |
| solo-isolate | 2B | 6,825 | 6,815 | 973 348 | 6,391 | 0,309 | 13,525 |
| solo-isolate | 3B | 6,675 | 6,662 | 974 332 | 6,391 | 0,307 | 13,373 |
| solo-isolate | 4A | 6,658 | 6,647 | 941 280 | 6,394 | 0,306 | 13,358 |

## Reprodukce

Z kořene repozitáře s tímto Draftem, Linux x86‑64, CPython 3.11.16, SQLite 3.53.1, Pydantic 2.13.5, pydantic-core 2.46.5 a g++ 14.2.0. Závislosti Pythonu musí být dostupné ve stejném prostředí pro všechny pracovní stromy. Při novém sestavení použijte prázdný dočasný adresář. Volbu CPU lze přizpůsobit hostiteli.

```bash
set -eu
export PYTHONHASHSEED=0 GITHUB_EVENT_NAME=gen2_l5_acceptance PYTHONUNBUFFERED=1
t=$(mktemp -d)
export PYTHONPYCACHEPREFIX="$t/pycache"
git worktree add --detach "$t/base" 2035ec678adc26ca5401f1f84fce1ec18f691803
git worktree add --detach "$t/b" a743590466534fad32e578a17b09361befd8f7b2
git worktree add --detach "$t/fix" 65386540a93dff0c860660bc6d03004829cde109
cd "$t/b"
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
python -m beta_engine.experiment_gen2.fax_canonical
export G2_L5=1 G2_INCR=1 G2_K27=1 G2_SHARE=1 G2_FAX_V4=1 G2_FAX_W21=1
export BETA_ENGINE_MATCH_WORKERS=0 BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2
export G2_FAX_OPEN=1 G2_FAX_SHARED=1 G2_FAX_NATIVE=1
# Na novém stroji nejprve sestavit W14. Zde se znovu použila ověřená SQLite z #2136.
FAX_V4_PAIR=1 FAX_V4_EVIDENCE="$t/pair" python -m pytest -sv tests/experiment_gen2/test_g2_fax_saved.py
FAX_W14_DB="$t/pair/l5.sqlite" FAX_W21_EVIDENCE="$t/proof" python -m pytest -sv tests/experiment_gen2/test_g2_fax_w21.py
python scripts/experiment_gen2_fax_cold.py "$t/proof"
G2_FAX_OPEN=0 G2_FAX_SHARED=0 G2_FAX_NATIVE=0 python scripts/experiment_gen2_fax_open_fixture.py "$t/pair/l5.sqlite" "$t/proof/l5.sqlite" "$t/saves"
cmp "$t/saves/fixtures.json" docs/diagnostics/experiment_gen2_fax_open/fixtures.json
python scripts/experiment_gen2_fax_open_reject.py "$t/saves"
python scripts/experiment_gen2_fax_shared_check.py "$t/saves" --cut before-publish
measure_shared_fax() { taskset -c 4 python scripts/experiment_gen2_fax_open_bench.py series "$@"; }
measure_shared_fax "$t/base" "$t/saves" "$t/shared-final.jsonl" --pair thread native --cuts before-publish before-last start w21
measure_shared_fax "$t/base" "$t/saves" "$t/solo-final.jsonl" --pair both solo --cuts before-publish
measure_shared_fax "$t/base" "$t/saves" "$t/shared-profile.jsonl" --pair thread native --cuts before-publish --profile
measure_shared_fax . "$t/saves" "$t/gc-final.jsonl" --pair gc both --cuts before-publish
measure_shared_fax . "$t/saves" "$t/compact-final.jsonl" --pair shared native --cuts before-publish
measure_shared_fax "$t/base" "$t/saves" "$t/solo-profile.jsonl" --pair both solo --cuts before-publish --profile
cd "$t/fix"
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
python -m beta_engine.experiment_gen2.fax_canonical
python -m pytest -v tests/experiment_gen2/test_g2_fax_{open,saved,slot_plans,canonical,w21}.py tests/domain/test_native_canonical_knockout_contracts.py tests/domain/test_calendar_group_withdrawals.py -k 'not test_saved_draw_after_migration and not test_pair_from_binding_w14_to_w21'
taskset -c 3,4 python scripts/experiment_gen2_fax_pair_bench.py "$t/base" "$t/b" "$t/saves" "$t/pair.jsonl"
measure_shared_fax . "$t/saves" "$t/off-gc.jsonl" --pair off gc --cuts before-publish
measure_shared_fax "$t/base" "$t/saves" "$t/recheck.jsonl" --pair thread native --cuts before-publish
measure_shared_fax . "$t/saves" "$t/solo-isolate.jsonl" --pair standalone solo --cuts before-publish
```

Doplňkové série lze zopakovat bez `taskset` ze stromu dané revize. Ve všech případech se použije `python scripts/experiment_gen2_fax_open_bench.py series <kontrola> "$t/saves" <nový_soubor> --pair <A> <B> --cuts before-publish`. Pro dva profilované průchody přidejte `--profile`. Každý záznam nese SHA skriptu, SHA checkoutu a úplné otisky vstupu a výstupu.

| Řady | Revize skriptu a B | Kontrola | Varianty |
| --- | --- | --- | --- |
| off-decode, gc-both, off-both, component-profile | `6862545f6d361e7ce1c4b56e66fe1588a4fd187d` | stejná revize | off/decode, gc/both, off/both, decode/both |
| plan, plan-profile, solo | `029cabf5e97b37563a4b8b47923db8597ccc8805` | #2139 | thread/shared, thread/shared, both/standalone |
| native-profile | `95a7e44109afffd46ae909e7565729df29e4284d` | #2139 | thread/native, s lokálním sestavením |

Pro samostatnou kontrolu duplicitního klíče v diagnostickém režimu spusťte v pracovním stromu B následující příkaz.

```bash
cd "$t/b"
export PYTHONPATH="$PWD/src:$PWD/scripts:$PWD"
G2_FAX_SHARED=0 G2_FAX_NATIVE=0 G2_FAX_OPEN_PART=gc SOURCE="$t/saves/before-publish.sqlite" python - <<'PY'
import os
import json, tempfile, shutil
from pathlib import Path
from experiment_gen2_fax_open_reject import L5Store, probe, sha
source = Path(os.environ["SOURCE"])
with tempfile.TemporaryDirectory() as work:
    copy = Path(work)/"private.sqlite"
    shutil.copyfile(source,copy)
    store = L5Store(copy)
    try:
        msg = probe(store, "duplicate", "Ambiguous or noncanonical")
    finally:
        store.close()
    assert sha(source) == sha(copy)
    print(json.dumps({"duplicate": msg, "unchanged": sha(copy)}))
PY
```

### Rychlá kontrola uložených důkazů

Tento úryvek spusťte z kořene finálního Draftu bez použití volby `-O`. Nepouští simulaci. Ověří identity dat, čtveřice včetně bajtů po Save, shodu s referenčními fázemi a počet výměn. Vypíše průměry otevření obou variant v sekundách.

```bash
python - <<'PY'
from pathlib import Path
from statistics import mean
import hashlib, json

p = Path("docs/diagnostics/experiment_gen2_fax_shared")
ref = p.parent / "experiment_gen2_fax_w21"
fixtures = json.loads((p.parent / "experiment_gen2_fax_open/fixtures.json").read_text())
proof = json.loads((p / "equivalence.json").read_text())
base = json.loads((ref / "reports.json").read_text())
matches = (ref / "matches.jsonl").read_bytes()
assert hashlib.sha256(matches).hexdigest() == proof["matches_sha256"]
assert len(matches.splitlines()) == 313
assert sum(json.loads(r)["rallies"] for r in matches.splitlines()) == 17360
assert base["w21_sqlite_sha256"] == proof["w21_sqlite_sha256"]
assert len(proof["phases"]) == 23
for phase in proof["phases"]:
    expected = base["reports"][phase["phase"]]
    for key in ("end", "rejected"):
        assert phase[key] == expected[key]
assert proof["audit"]["publication"] == base["reports"]["audit"]["publication"]
groups, outputs = {}, {}
for line in (p / "runs.jsonl").read_text().splitlines():
    r = json.loads(line)
    f = fixtures[r["cut"]]
    assert r["exit"] == 0 and r["input_sha256"] == f["sha256"]
    assert r["source"]["cp"] == f["checkpoint"]
    assert r["source"]["root"] == f["root"] and r["source"]["tour"] == f["tour"]
    assert outputs.setdefault(r["cut"], r["output_sha256"]) == r["output_sha256"]
    groups.setdefault((r["series"], r["cut"]), []).append(r)
assert len(groups) == 15
for key, batch in groups.items():
    assert "".join(r["arm"] for r in batch) == "ABBA"
    print(*key, *(round(mean(r["open"]["wall"] for r in batch if r["arm"] == a), 3) for a in "AB"))
pairs = [json.loads(r) for r in (p / "pair.jsonl").read_text().splitlines()]
assert "".join(r["arm"] for r in pairs) == "ABBA"
for r in pairs:
    assert r["exit"] == 0 and len(r["readers"]) == 2
    assert {q["root"] for q in r["readers"]} == {fixtures["before-publish"]["root"]}
    assert max(q["start"] for q in r["readers"]) < min(q["end"] for q in r["readers"])
PY
```
