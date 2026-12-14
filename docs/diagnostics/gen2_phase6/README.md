# Squash Engine · Generation II · Phase 6

**Interní integrační kandidát.** O merge rozhoduje Radim. [Aktuální strojový stav](status.json) · [lokální obnova](local.md) · [dřívější postup](https://github.com/Jasmetk0/squash-tour-beta/blob/1bf0cfe7dc24c71c95b2fe67ace32a30774f71ca/docs/diagnostics/gen2_phase6/README.md) · [předání Phase 5](../gen2_phase5/README.md).

## Výsledek na 60c378bf

**[Draft #2189](https://github.com/Jasmetk0/squash-tour-beta/pull/2189) · [úspěšná akceptace FAX](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49352456193/job/151877152554) · [měření, otisky a kontroly](fax-verified.json)**

Na `60c378bf209b559c3809a7a6c0225aba5ee52089` se v Chromu podařilo odehrát Finals na obnoveném S1 W61 s 1 000 hráči, uložit výsledek a přejít do S2 W1. Nezávislá reprodukce se stejnými výchozími doklady došla přes všech 80 edic, 3 396 zápasů a 3 476 přídělů bodů do S2 W2. Žádný turnaj druhé sezony se nehrál. Všech devět dočasných obnov prošlo. Databáze z úloh zanikly. Pro vlastní uchování použij [ověřený lokální postup](local.md). Na buuk nedošlo k merge.

Při dalším převzetí ověřit změny hlav a výsledky kontrol v [status.json](status.json). Největší čekání při herní akci je v řešení účasti na Finals. Na soukromé kopii před Finals odděleně profilovat kvalifikaci, sestavení losu, kontrolu Preview a zápis. Ještě nevíme, jaká část připadá na jednotlivé výpočty. U startu oddělit spuštění Chromu od otevření stránky v již běžícím prohlížeči. Zachovat limit 120 s, přísné ověřování a oddělené identity. Nepřepínat výchozí klient ani Gen I. #2169 zůstává blokováno. Čeká také test na cílovém Windows, rozhodnutí o viditelnosti a schválení kalendáře druhé sezony.

## 1. Složení a hranice integrace

- Ověřený buuk `e8fb488147ea606d6083334c53c3f381c972e970` zůstává beze změny. [Společný strom devíti PR](https://github.com/Jasmetk0/squash-tour-beta/commit/43fb8b9019f3cdd877044fa1971e23da84304231) má 85 změněných cest. GitHub porovnáním potvrdil všech devět hlav v historii. [Podrobné piny](status.json). #2183 zahrnuje #2168, #2180 a #2181. #2174 obsahuje #2172.
- Pořadí pro vlastníka je #2171 → #2186, #2174, #2182, #2178, #2179, #2185, #2183 → #2187. Po skutečném začlenění rodičů přesměrovat #2186 a #2187 na buuk a ověřit rozdíl, CodeScene a ostatní kontroly. Na finální hlavě buuk vyžadovat vlastní výsledky. Společný strom podruhé neslučovat.
- #2189 nad společným stromem zahrnuje [#2169](https://github.com/Jasmetk0/squash-tour-beta/pull/2169) na `924b982acc7e7f914aa6549c239429609c2a69d7`, vybranou implementaci [Finals](https://github.com/Jasmetk0/squash-tour-beta/tree/a8b129234f449dd676c48413624edcc5b0e5580c) a [aktivního okna](https://github.com/Jasmetk0/squash-tour-beta/tree/a0f5331e3fecbe768b374985bc1ca7b22e75b41e) nad #2186. Identifikátory pro přesné porovnání generuje pouze diagnostika. Seedová politika, sportovní pravidla a samostatný replay zůstávají. Kandidáty E–H, alternativní ranking ani #2176 nezačleňovat.
- [Přímý Admin](https://github.com/Jasmetk0/squash-tour-beta/blob/aa7b74a3049066e662030af0f52ab79a4ac47466/docs/GEN2_ACTIVE_WEB.md) vyžaduje místní server s volbami SQUASH_GEN2_READ_V2=1 a --web i parametr gen2=active v URL. Původní API a výchozí klient zůstávají. Uživatelský režim, oprávnění a viditelnost vyžadují schválení. Interní data se nepřipojují k Vieweru. Jde o lokální vývojový nástroj, bez schválení pro veřejné vystavení.

## 2. Skutečné hraní

### Přímý Admin na 60c378bf · 1 000 hráčů a 79 uzavřených edic před Finals

[Úspěšný běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49352456193) trval od přípravy přes devět obnov až k nezávislému replayi. Vlastní prohlížečová část začala z nezávislé obnovy W61. Chrome 158.0.8127.88 na Linuxu, čtyři dostupné procesory, 15 700 MiB paměti. První načtení zobrazilo 1 000 hráčů, Top 20, seznam edic, 35 zápasů z historického detailu a stránku příspěvků. Preview ukázalo osm účastníků Finals.

| Měření v sekundách | Výběr Finals | Po restartu, převzetí losu |
|---|---:|---:|
| Připravený server | 6,019 | 5,968 |
| První použitelná obrazovka od spuštění serveru | 17,027 | 6,520 |
| První dostupná akce | 17,111 | 6,550 |
| První aktivní GET | 1,430 | 0,079 |
| Preview včetně vykreslení | 33,472 | 4,328 |
| Execute včetně aktualizace | 79,362 | 4,368 |
| Save včetně aktualizace | 0,260 | 0,124 |

- První aktivní požadavek začal 15,545 s od startu, tedy přibližně 9,526 s po přípravě serveru. Interval zahrnuje spouštění prohlížeče i aplikace. Druhý aktivní GET 1,371 s. Vykreslený detail 5,039 s. Úplný GET po výběru a Save 89,444 s, po přechodu do S2 W1 90,426 s. Včetně vykreslení 89,558 s a 90,530 s. Limit 120 s zůstal, cíle 10, 1, 3 a 30 s pro první otevření, aktivní GET, detail a úplnou historii při studeném startu nesplněny.
- Server potvrdil aktivní kontrolu historie před Preview. Síťový záznam prokazuje překryv původního čtení s Preview i Execute. Původní odpověď klient nedokončil po 112,881 s a její data se nestala aktuálními. V tomto běhu tedy nebyl nutný timeout. [Vynucené vypršení při zápisu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49344100062) je oddělená regrese na rodiči a na opravě. Změna proti aa7b74a3 se týká jen TourHistory a testu. Neplatná data stále klient odmítá.
- Po restartu souhlasil přesný Saved HEAD po výběru. Převzetí losu, tři operace next-slot za 0,670 / 0,497 / 0,967 s, potvrzení výsledků za 0,426 s a přechod do S2 W1 za 1,425 s. Jde o Execute včetně aktualizace UI. Tři sloty byly uloženy společně po třetím, potvrzení i přechod měly vlastní Save. Původní úplný GET zůstává kompatibilní. Měření patří volitelné cestě v2/verified.
- Největší společný vzorek RSS byl 5,442 GiB v první relaci a 4,639 GiB v druhé. Samostatná maxima rodiče 1,536 GiB, workerů 2,770 GiB a Chromu s ovladačem 1,734 GiB v první relaci nenastala nutně současně. Vzorkování po 150 ms může započítat sdílené stránky vícekrát. Neověřuje Windows s 8 GB.
- [Cílená sada](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49352462480) zahrnuje 229 backendových případů, osm webových testů, proložení zápisu s drženým čtením a [další restart ve W4](browser-corrected.json). Změny během Restore, cizí Run a Branch, poškozená data a zrušení čekání mají samostatné kontroly. Nejsou součástí jednoho průchodu W61.

### Obnova W13 a první operace W14 na 60c378bf

[Chrome s jediným dostupným logickým procesorem](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49354052605/job/151882898918) · [síť a doklady](one-cpu.json). Obnova ve čtyřech samostatných adresářích s kontrolou změněné evidence, shoda všech 69 položek a 148 příkazů až do W13, ověřená shoda zdrojového souboru 126 754 816 B. Administrátor v S1 W14 dostal 1 000 hráčů, Top 20 a 18 uzavřených edic. Server 7,673 s, použitelná obrazovka 17,851 s. První aktivní GET 0,727 s a další 0,675 s. Detail 11,280 s. Sériový režim nechal před herní akcí dokončit plné čtení historie za 112,927 s. Preview 2,811 s, Execute včetně aktualizace 5,419 s, Save s aktualizací 0,242 s. Nový úplný pohled v UI po Save 0,324 s. Vrchol součtu RSS 2,72 GiB. Bez samostatných procesů pro čtení. Omezení afinity na jedno jádro platilo pro server i Chrome. Linux měl k dispozici 15 983 MiB paměti. [Postup pro vlastní disk](local.md).

### Pozdní FAX na 7d69b599 s pomocným serverem

[Skutečný Chrome](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49312825236/job/151734695358) · [síť, časy obrazovky, otisky, replay](fax-first.json). Obnova S1 W61 s 1 000 hráči a 79 uzavřenými edicemi. Otevření žebříčku, hráčů, zápasů a příspěvků, spuštění úplné kontroly a skutečný výběr osmi účastníků. První čtení klient přestal přijímat po změně. Nové ověření po Save uspělo. Po restartu převzetí losu, tři sloty, potvrzení výsledků a přechod do S2 W1.

| Úsek v sekundách | Výběr | Po restartu, převzetí losu |
|---|---:|---:|
| Server | 6,266 | 6,268 |
| První použitelná obrazovka od startu | 12,603 | 6,857 |
| První dostupná akce | 12,654 | 6,891 |
| Preview včetně zobrazení | 37,789 | 4,697 |
| Execute včetně aktualizace | 78,338 | 4,666 |
| Save včetně aktualizace | 0,150 | 0,127 |

První aktivní GET 1,427 s, opakovaný 1,375 s, detail v UI 5,051 s, nový úplný pohled po Save 92,717 s. Potvrzení výsledků včetně aktualizace 0,428 s. Maximum součtu RSS současně 5,49 GiB včetně Chromu. Vzorkování po 150 ms může započítat sdílené stránky vícekrát. Linux, čtyři dostupné procesory, 15 700 MiB RAM. Referenční Windows se 4 jádry, 8 GB RAM a SSD zatím chybí. Nedokládá dvojnásobek L5.

### Přímý Admin na aa7b74a3

[Pozdní FAX](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49318977861/job/151756643830) · [síťové události a devět obnov](fax-direct.json). První použitelná obrazovka 16,187 s, výběr osmi účastníků v Preview 44,701 s při potvrzeném serverovém čtení historie. Kontrola historie vyčerpala 120,001 s. O 1 ms později klient přerušil vlastní čekání na Execute po 75,196 s bez potvrzené odpovědi. Nelze z toho určit, zda server stihl zapsat Draft. V tomto pokusu se v prohlížeči neprovedly Save a restart. Celý workflow skončil chybou. Samostatná pevná reprodukce přesto dokončila Finals i obnovu S2 W2, 730 kroků přes 336 revizí bez kotvy a přesnou shodu všech tří archivních kontrol.

[Menší akceptace](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49322630239/job/151769818830) · [přesné časy](browser-verified.json). Test W52 ve W4 s osmi hráči, dvěma živými a žádnou uzavřenou edicí. Dva příkazy next-slot, dva Save, nové čtení historie po obou operacích a nový proces. První obrazovka 5,564 s, po restartu 5,328 s.

[Další kontroly](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49322630239) zahrnují 229 backendových testů, samostatné proložení skutečného zápisu s drženým čtením a šest testů webu. Souběžné změny Saved, Working Draft a Restore byly zkoušeny řízeně. Staré odpovědi nesmí přepsat nové identity. Zrušení čekání klientem může nechat pracovní procesy bezpečně doběhnout. Při omezení prostředků se čtení řadí za sebe. Úplná kontrola edic v klientovi se liší od replaye všech příkazů.

## 3. FAX, archiv a další sezona

V referenčním průchodu 60c378bf bylo 40 turnajů po 35 zápasech, 39 po 51 a sedm zápasů Finals. U bodů jde o 40 × 36 + 39 × 52 + 8. Z 914 profesionálů se podle 3 432 způsobilých přídělů k W60 a Best 15 uplatnila dvě přímá místa a šest míst z Race. Sedm zápasů v 2., 4. a 6. slotu přineslo 382 výměn a 5 600 bodů. Bez odhlášení, náhradníci mají samostatné testy. Shoda všech 23 nativních Saved, historie i otisků příkazů s [původní referencí](https://github.com/Jasmetk0/squash-tour-beta/blob/60c378bf209b559c3809a7a6c0225aba5ee52089/docs/diagnostics/gen2_phase6/reference.json). Po migraci 336 revizí a 730 příkazů bez použití kotvy. Prohlížeč má vlastní identifikátory a úkony, jeho nové HEAD se neporovnávají jako pevné testovací identity.

| Čistý bod | Velikost SQLite v bajtech | Obnova |
|---|---:|---|
| prestart | 145 711 104 | prošla |
| W2-open | 15 933 440 | prošla |
| W13 | 126 754 816 | prošla |
| W26 | 248 299 520 | prošla |
| W39 | 371 290 112 | prošla |
| W52 | 495 222 784 | prošla |
| before-finals | 569 511 936 | prošla |
| after-finals | 571 351 040 | prošla |
| S2-W2 | 575 021 056 | prošla |

Všech devět dvojic Saved HEAD a kořene souhlasí i s aa7b74a3. Poslední HEAD `gen2-saved-e83b69f28d685a6480f531ba85ef219a`, kořen `83f6dd771a44f23bc3eca9e6e71dcd4f8a2802af299002f231833e808826fda4`. Obnovení souboru vyžaduje původní archiv i nezávisle uložený důvěryhodný otisk. Přesná verze enginu se kontroluje i tehdy, když SHA mění jen web.

- Na 7d69b599 nezávislá diagnostika dosáhla S2 W2, 80 potvrzených edic, 3 396 zápasů a 3 476 přídělů bodů. Race k publikaci W60 použila 3 432 přídělů a 914 profesionálů, Best 15, dvě přímá a šest dalších míst. Bez odhlášení, náhradníci zkoušeni samostatně. Finals měly sloty 2, 4 a 6, 382 výměn a 5 600 bodů. Od migrace replay bez kotvy provedl 730 příkazů přes 336 revizí. Souhlasí 23 původních nativních Saved, posloupnost revizí i otisky příkazů.
- [Lokální obnova](local.md) používá samostatnou čistou kopii jediné kariéry a větve, konzistentní SQLite backup, kontrolu WAL, manifest, samostatný důvěryhodný otisk a ověření po obnově. Working Draft je překážkou archivace. [Předstartovní obnova mezi složkami](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49319238039) na aa7b74a3 ověřila 145 711 104 B a odmítnutí změněných dokladů. Testovací prostředí zaniká. Žádná SQLite není v Gitu ani ve veřejných artefaktech. Bez lokální soukromé kopie jsou k dispozici jen doklady.
- [Obnova mezi adresáři](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49343451837) na aa7b74a3 překročila předstartovní hranici a migraci W2. W13 obnovila 126 754 816 bajtů beze změny. Všech 69 položek historie včetně migračního základu a 148 příkazů odpovídá referenčnímu průchodu.
- S2 W2 je pokračování kalendářního času, žádné odehrané turnaje druhé sezony. Před novou hrou musí vlastník potvrdit další kalendář, edice, autority a pravidla. Připravit oznámení a přihlášky ve správném předstihu už v S1, upravit plan_regular_entries, omezení v fax_regular_sources.pending a kolize identit příkazů v dalším ročníku. Nevkládat zpětně chybějící údaje. Odložit 25 sezon, přepnutí z Gen I i vydání do produktové akceptace.

## 4. CI a kvalita

- [Fast CI #2189 na 60c378bf](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49352475009) trvala 21:17. Všech 5 395 přidělených případů má výsledek, 5 390 prošlo, 5 plánovaně přeskočeno, bez překryvu. Třináct shardů. Nejdéle běžel shard 0 s testy uzavření výsledků na W52 a W80, 18:22 za celý job. [Stav kontrol a časy shardů](quality-current.json) · [ověření výstupů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49357207451). SonarCloud uspěl. Přesná shoda výsledků s aa7b74a3 i všech devíti souborů FIFA s #2187. Kontrola proběhla za běhu pozdního FAX. Stav dalších kroků zachycuje status.json.

- [Fast CI #2189 na aa7b74a3](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49322658832) 20:38, 5 390 úspěchů, 5 přeskočení, nula překryvů. Shard 9 měl 17:39. [Kontrola podle SHA](quality.json) · [porovnání výstupů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49332852302). SonarCloud #2189 prošel. CodeScene na této základní větvi nehlášeno. Na nezměněném buuk SonarCloud selhal se spolehlivostí D a bezpečností C.
- [#2169](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49324906843) prošlo Fast CI s 5 279 úspěchy, 5 přeskočeními a bez překryvu. SonarCloud prošel. Po úpravě verify_root, _require_original_main, _edition a kontrole duplicit stále [31 souborů pod prahem CodeScene](codescene-final.json), původně 32. Neobcházet kontrolu.
- [Draft #2190](https://github.com/Jasmetk0/squash-tour-beta/pull/2190) navazuje pouze na #2187. [Párové A/B/B/A](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49314765833) pro dva moduly W2 zkrátilo 685,006 na 668,370 s. [Opačné pořadí](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49325006846) potvrdilo nezávislost. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49327686198) 22:47, 5 111 úspěchů, 5 přeskočení, žádný překryv. Stejné výsledky testů jako na #2187. Úspora 2,43 % platí pouze pro vybrané moduly. #2189 ji neobsahuje.
- Devět výstupů FIFA #2189 a #2187 má stejné SHA-256. Čtenáři přes read_review respektují stejnou rezervaci jako vydavatel. Při přímém čtení souborů mimo tento protokol je nutné výměnu koordinovat.
