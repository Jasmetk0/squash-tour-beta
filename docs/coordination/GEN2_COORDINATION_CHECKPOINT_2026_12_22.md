# Squash Engine · převzetí koordinace 22. prosince 2026

**Stav HOLD.** Tento záznam je na ověřovací větvi. Nepřenášet její historii ani pomocná workflow do buuk. Závazné změny vyžadují souhlas vlastníka s konkrétním PR a SHA. Žádné zapnutí výkonových přepínačů. Viz #2380, #2383, #2386 a [aktuální kandidát #2387](https://github.com/Jasmetk0/squash-tour-beta/pull/2387).

## Rozhodnutí vlastníka

- [DECIDED] První pre-alpha musí umožnit hrát ATP 2000–2026 všech 27 sezon. Dvě sousední sezony slouží jako mezikrok. Všechny světy hrají squash ve společném Gen II.
- [DECIDED] Schvaluje se konkrétní verze šablony s výslovným seznamem edic. Novou výjimku, změnu obsahu nebo rozsahu znovu předložit vlastníkovi. Počet nasazených v kvalifikaci ATP řídit verzí pravidla šablony. Ponechat obecné pravidlo pro ostatní světy. Toto rozhodnutí neschvaluje žádný konkrétní výčet ani datové zdroje.
- [PROVISIONAL] Vázat souhlas na ID a otisk šablony, seřazené klíče a otisk edic, období, zdroje a seznam samostatně schválených odchylek. Kontroly musí odmítnout mezeru, překryv, změnu otisku, neznámou edici nebo neschválenou výjimku. Uložená kariéra čte původní verzi, aktualizace vyžaduje samostatný návrh.
- [DECIDED] Připravit omezené interní preview a ověřit spuštění. Bez samostatného rozhodnutí neměnit viditelnost, historii ani uložená data. Další systematický sběr z nejasných zdrojů zůstává pozastavený.
- [DECIDED] Po důkladném ověření má nové nativní Gen II Tour zakládat s logical-week.v2. Existující kořeny včetně chybějícího pole v1, Replay, Restore a Fork musí zachovat původní pravidla. Migrované světy se tímto rozhodnutím nemění.
- [DECIDED] Neexistují reálné kariéry Gen I vyžadující trvalou podporu. Zachovat referenční běhy a důkazy. Nejprve přenést jedinečné sportovní kontrakty do Gen II a prokázat nativní ekvivalenty. Potom izolovat migrátory a Saved v2 za testovací rozhraní, odpojit produkční importy a navrhnout odstranění samostatným PR. Nezavírat #2164 a #2368.

## Podmínky bezpečné integrace

1. Ověřená základna buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68`, strom `013e4549450eaf18339fe328c2def88923669ecc`. #2360 a přímé PR #2387 mají hlavu `fb734d9d9186ad0b1545d212836a460d93d78c12`, +347 / −0, rozdíl 921 souborů. Syntetický commit GitHubu `3041198d13720fb8f4121a029977e5c491cd599d` má oba správné rodiče a stejný strom jako hlava `b01f19427684dff8da48e02e2ac508b882b086bd`. Po každém posunu znovu přepočítat.
2. Aktivní ruleset 24894900 vyžaduje PR a umožňuje merge commit. Nevyžaduje Fast CI ani schvalovatele. #2295 už obsahuje Part of #2107. Prověřit nepřímé označení předků při merge. Ze staré inventury je 67 hlav předky kandidáta. Před rozhodnutím znovu projít čerstvý seznam. #2107 má zůstat otevřené pro #2378 a #2377.
3. Ručních 11 běhů na stejném SHA je zelených. Ve 23.52 CET prošlo na #2387 celkem 36/44 workflow, z 33 cest dle #2383 prošlo 30. Běžely ještě Native Saved Writer One-Encoding A-B, Saved v2 season acceptance a Pre-alpha FAX Reference Preparation. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599793) a [Fast CI nad opravou](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51185206328) probíhaly. Stav znovu načíst. Na #2387 kontrolovat zvlášť všech 33 cest z #2383, Fast CI Final, chybějící či přeskočené úlohy a zjištění diagnostických workflow. [Windows diagnostika](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599313) po opakování prošla, ale scénář ručního páru stále vrací 409 a MANUAL_PAIR_NOT_AVAILABLE_TO_RUN. První běh selhal na čekání po obnovení stránky. Nezaměnit úspěch diagnostiky s hratelností.
4. #2385 `dee4e5aed2bd7fb9dc8a84ca75e75a2607303f1c` samostatně 3/3 workflow. #2388 `f932444adb0aa80e31c272b871f0e6847b1c1861` ověřuje přesné tři změny na #2360, strom `7323b4b7d22b3306b12aa96c95e89b0634deae59`. Nikdy neslučovat #2388 do zdrojové větve. Test #2385 porovnává všech 14 kořenů, včetně náhradní čtveřice. [Zkouška SQLITE_FULL](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51188706084) s omezením počtu stránek prošla i na původním #2388. Workflow je červené, protože předpoklad další chyby na kontrolní verzi se nepotvrdil. Nepřebírat změnu rollbacku bez důkazu. Test neprokazuje odolnost proti každé chybě disku.
5. Preferovat jediný opravený strom #2388 proti buuk s novou akceptací, pokud nelze zaručit odstávku a bezprostřední druhý merge. Jinak po výslovném souhlasu s oběma kroky začlenit #2387 merge commitem a okamžitě samostatně prověřené #2385. Zamezit práci s kariérami i publikaci v mezistavu. Zkontrolovat bázi, hlavu, oba rodiče, strom a CI před pokračováním. Předem ověřit obnovitelné kopie SQLite mimo workspace. Návrat přes samostatný schválený revert PR v opačném pořadí vůči prvnímu rodiči. Nikdy nenechat aktivní vydání bez opravy. Obnova souborů vyžaduje vlastní zálohu.
6. Zbývá rozpočet paměti celého stromu procesů, dlouhý meziplatformní rozdíl, zelená regrese a souhlas vlastníka. Po začlenění infrastruktury #2257 prověřit stabilní Fast CI Final i pro docs-only PR a teprve poté požadovat povinný status. Test Suite 2.2 má kontrolovat výběr proti úplnému sběru testů a evidovat výjimky.
7. Následuje #2256 s aktualizací rozsahu, #2378 před #2377, #2371, sekvenční oprava `57b9f9bcd4c2da2e3659fdfd99989cad0f2f6876`, #2381, #2379 a #2376. Vždy porovnat již přítomné změny, hlavně sekvenční opravu obsaženou v #2381. Nové opravy správnosti mají přednost před aktivací optimalizací.

## Co bylo ověřeno

- [Společný test](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51185589279/job/158091120130) na `1ebc28a55fca12b3aa5640feaf2a89804bde5d89` skládá #2381 38d20f90, #2385, #2378 a #2377, #2379 82bcd248 a #2376. Nezávislé sestavení z diffů v dočasném indexu kontroluje shodu včetně #2388. C++ sestavení a kontrola prošly. 321 testů a znovu test odmítnutého zápisu s nativním ověřením. Celé workflow neprošlo kvůli samostatnému důkazu 13 regresí na čistém #2360.
- [Appendix A](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51185589279/job/158091119425) reprodukoval všech 13 problémů. Opravy izolované na fix/gen2-bootstrap-recovery-contracts-20261222. Prvních pět řeší bootstrap a přesnou kontrolu draft_recovery. Další zahrnují rozpoznání walkover bez engine_input, zákaz zápisů při totožném opakování obnovy žebříčku, připravenou Health druhé větve a předpoklady rozpisu. [Opravená sada](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51190735854/job/158108835679) na `9de5a0d55c3eda4601e3a439b1428e02d1b88138` prošla 21/21, všech 13 původních případů a osm souvisejících kontrol. U testu finálového walkoveru se nejprve ověřuje skutečné odmítnutí chybějícího žebříčku. Pro vlastní test následků walkoveru je připravenost pavouka simulovaná v testu nad uloženým losováním. Ověření jedné cílové sady není důkaz celé regrese.
- [Řízené porovnání #2382](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51185589279/job/158096244936) na 6dd254d9, 48 hráčů, W61, seed 2030001, vytvoření a 20 příkazů včetně prvního slotu. Windows 2022 a Ubuntu 24.04 x64, Python 3.12.10, shodné verze hlavních Python závislostí, rozdílné SQLite, zlib a překladače. Shoda 21/21 kontrolních bodů. Další krok je rozšíření na první odlišný krok původní velké kariéry se stejnou historií.
- [Nezávislý experiment #2384](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51185589279/job/158091120179) na buuk a složené větvi. U migrovaného běhu 36 hráčů shodná ID vždy 0 změněných hráčů. Posunutá sekvence ID dává ve W3–W6 postupně 0, 8, 14 a 19. Dřívější 13/36 závisí na ID. V1 užívá policy_id, checkpoint.fingerprint včetně technické identity, seed, hráče a atribut. V2 z #2266 místo checkpointu využívá logickou polohu týdne v kalendáři. Režim se musí propsat do schváleného kořene. Starý náhled nesmí potvrdit jinou verzi. [Kontrola otisků](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51189244611) potvrdila shodu explicitních režimů před změnou i po ní. [Ověření aktualizace Adminu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51190521471/job/158108111936) prokázalo pokračování spravované kariéry v1, odmítnutí staré rezervace, její zachování až do výslovného zrušení v izolovaném testu, nové založení v2 a restart. Stejný běh zopakoval i zkoušku SQLITE_FULL na nezměněném runtime #2388 a prošel.

- [Kontrola šablon #2258](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51190930757/job/158109481804) proti #2388. Pythonový test z `53814bb3d563da2810004f0cb7cf44eaca27f28e` ověřil 11 syntetických KO případů a 11 očekávaných odmítnutí. Pracuje v doménové vrstvě. Neprokazuje odehrání v nativním Adminu, import ani povolení k distribuci dat. #2258 udává pro roky 2024–2025 odlišné počty nasazených v kvalifikaci u 114/123 KO. Dvojnásobek nelze plošně odvodit pro jiné roky.

- [Kandidát RNG](https://github.com/Jasmetk0/squash-tour-beta/compare/f932444adb0aa80e31c272b871f0e6847b1c1861...b88dab09e14c7d2a2fd0362f27ed0e99699d26ae) a [zelený běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51189670442/job/158105203633). 13 testů, samostatný Replay 10 kroků předchozí verze bez změny souboru, na kopii Fork a Restore a 11 kroků bez kotvy. W30 s ověřováním C++ do další sezony W5, dvě větve 41 a 47 kroků, tři zápasy a 197 výměn. Interní CLI dovoluje výslovný kontrolní režim checkpoint.v1. Výchozí režim je zatím změněný pouze na této izolované větvi.

### Poznámky k review

- #2385 odkládá publikaci viděných řádků až za úspěšný žurnál a při odmítnutí vrací paměťovou kopii. Není to nástroj na opravu dříve poškozených revizí. Před nasazením zálohovat a auditovat, zvlášť řešit bezpečné hlášení uživateli. Starý komentář CodeScene k počtu argumentů zkontrolovat proti aktuální hlavě.
- U #2381 a #2379 zachovat výchozí stav nových přepínačů. G2_GC_FREEZE má v základu výchozí hodnotu 1, jde o procesní účinek. #2381 mění okamžik zmrazení. Před výkonovou akceptací zkusit opakovaný souběh otevřené kariéry, čtenáře a vadného Restore, měřit paměť i po jejich zavření. Dále porovnat nativní kódování i fallback a omezení životnosti sdílených množin, cachovaných přihlášek a přípravy. Cílené testy nepokrývají dlouhodobý růst paměti.
- Automatický komentář CodeQL na #2387 ukazuje na gen2_managed_admin.py, obsluhu _ReviewedFaxDraftPending. V daném SHA je jediným zdrojem textu konstantní výzva k uložení. Doporučené zpevnění je vracet ji přímo v odpovědi a nepřenášet text výjimky. Nález není tímto uzavřen.

## Pořadí blokátorů po #2386

| Priorita | Stav a praktický důsledek | Důkaz požadovaný před uvolněním |
|---|---|---|
| P0 | Zápis a obnova po chybě. L5 žurnál ukládá sorted(digests), tedy názvy komponent. Při obnově znovu provede příkaz. | Ověřit i výsledek na nové verzi žurnálu, bezpečný režim čtení při odmítnutí, kontrolované rozhodnutí o draftu a test aktualizace. Historii nepřepisovat. |
| P0 | Determinismus nativních kariér a regrese. | Matice stará a nová verze, Replay od kořene, Restore, vnořené Fork, shoda sportovních dat, odlišná technická ID, CI všech podporovaných kontraktů. |
| P1 | Obnova populace a růst mladých. Počáteční kohorty nevystačí jako důkaz 27 sezon. Projekce z auditu není dlouhý běh kandidáta. | Syntetická simulace 27 sezon, příchozí, odchody, věkové a výkonnostní rozdělení, postup do špičky a reálná obsaditelnost turnajů. Před laděním schválit cíle. |
| P1 | Časově proměnlivá pravidla, přenos KO a kvalifikace do společné Tour, FAX z Adminu. | Jedna šablona přes změnu pravidla, zachovat staré body a žebříčky, odehrát Q a KO i skupiny. Admin bez závislosti na tests/support, od založení po další sezonu. |
| P1 | Práva a datové balíčky. | Oddělené schválení práv, sportovních parametrů a technické proveditelnosti. Viz inventura níže. |

### Výkon

Nejprve W14 s rezervou pod 8192 MiB pro procesní strom a úplnou kontrolou obnovy. Pro #2372 obnovit starý pin, přidat ověřené vstupy a použít párový postup #2384 na jednom runneru. Samostatně uchovat historickou referenci s původním RNG a nový režim. Srovnávat pouze stejné režimy, stejné vstupy, počty příkazů a výsledky. Cíl je FAX v0.3, 1040 hráčů, 61 týdnů sezony, 75 řádných turnajů a Finals, 5258 zápasů a kontrola 634 Saved příkazů proti referenci. Zapsat S0, S1 a další sezony zvlášť, wall a CPU, Preview, Execute, Save, fáze, RSS procesu i stromu, SQLite a WAL, cold reopen, Audit, Restore a pokračování, všechny kořeny a sportovní výsledky. Přínosy #2381 a #2379 se nesčítají. Plná párová sezona zatím není změřená.

### Zbývající rozhodnutí

Cílový počet aktivních hráčů a dobrovolných odchodů, rychlost rozvoje, závazná velikost FAX pro produktovou akceptaci 76 nebo 80, uchování starých logů. Pro měření držet 76. Do rozhodnutí logy zachovat.

## Inventura již veřejných dat ATP

Snímek z 22. prosince 2026. Účelem je rozhodnutí vlastníka o rozsahu distribuce. Inventura není licenční posudek. Platí [interní pravidla pro historická data](../TENNIS_DATA_RIGHTS_RELEASE_GATE.md) a [produktová kontrola](../PRODUCT_RELEASE_COMPLIANCE_GATE.md). IP-02 zůstává otevřené. Zdroje, úplné texty ani databáze zde znovu nepublikujeme.

| Místo | Zjištění | Meze |
|---|---|---|
| Veřejný squash-tour-beta | V buuk a #2360 odpovídají všechny položky config. Pod reference_packages/atp_tour_1990_2026 je 20 souborů, 5 256 132 bajtů. | Kalendář obsahuje 37 záznamů pokrytí a 2 407 výskytů, z toho 1 636 v letech 2000–2026. Záznam není automaticky odehraná edice. |
| Katalog | 164 sérií a 23 squashových profilů, z toho 19 KO a 4 skupinové. | Počty výskytů, sérií a profilů nelze sčítat. Oddělit podklady turnajů, pořadatelů, ProTennisLive, médií a komunitních zdrojů. |
| world_packages/atp_earth | 3 762 souborů, 90 341 303 bajtů. | Patří sem i geografické a populační podklady. |
| earth_research | Cesty obsahující atp, tennis nebo grand_slam zahrnují 1 911 souborů, 86 768 507 bajtů. | Filtr názvů, nikoli významový audit obsahu. Pokrývá zdroje, pozorování, manifesty, kalibrace a země. |
| Výzkumné PR | 44 z inventury #2380 ověřeno otevřených na odpovídajících hlavách, 43 draft, 38 nad větví #1919. | Překryvy jsou zásadní. Viz seznam níže. |
| Souhrn #2258 | 1 742 rozpracovaných historických profilů, 584 označených úplných, 1 158 neúplných. Zvlášť podmíněná položka Next Gen 2026. | Stav podle autorů rešerší, bez nového ověření primárních zdrojů. |
| GitHub Actions | 24 kontrolovaných běhů má dosud neexpirovaný artefakt real-tennis-research-views, celkem 23 832 264 bajtů, expirace 1.–12. března 2027. | Metadata u přesných SHA, obsah všech artefaktů ani anonymní přístup neověřen. |
| Windows preview #2360 | [Přímá kontrola cest](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51188390675/job/158100803952) v balíčku běhu 51155826465, 44 619 427 bajtů ZIP, expirace 21. ledna 2027. Shodné počty 20, 3 762 a 1 911 souborů, rozbalené délky 5 314 811, 92 394 972 a 88 775 045 bajtů. | Shoda počtů neprokazuje bajtovou shodu. Původní builder kopíruje všechna sledovaná config. Žádný nový upload při inventuře. |
| Veřejný squash-engine-archive | buuk c29844361c4f60d9cedf2d1cc9e362092c1129f2, ve 150 položkách stromu žádná shoda filtru cest. | Nevylučuje data pod jinými názvy, ve starých commitech, přílohách či odvozených kopiích. |

V době dotazu hlavní repozitář nevrátil žádná GitHub Releases. Zbývá historie, jiné větve, forky, dřívější sestavení a další odvozené exporty. Samotné vypršení artefaktu neřeší dříve stažené kopie. Nevyvozovat z veřejné viditelnosti souhlas s šířením.

### Omezené interní preview

[Změna sestavení](https://github.com/Jasmetk0/squash-tour-beta/commit/9280bebc69bbb5580bdea51dc863f0525f02fdeb) zavádí seznam konkrétních Git objektů pro 58 souborů oficiálního FAX a 6 souborů základní konfigurace. Změnu obsahu musí někdo znovu posoudit a aktualizovat seznam. Jiná data z config se nekopírují. [Ověřovací běh bez uploadu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51189554227) kontroluje výsledné soubory a spouští skutečnou aplikaci na Windows. Na Windows Server 2025 prošlo 97 testů, shoda všech 64 souborů a spuštění zkompilovaného programu, vytvoření prázdného Run v UI, uložení do SQLite, kontrola zálohy i restart. Platí jen pro nové instalace, stávající uživatelské složky se nepřepisují. Toto technické omezení nezakládá oprávnění k veřejnému vydání, nekontroluje všechny řetězce ve zdrojovém kódu ani historické sestavení. Před publikací samostatně prověřit obsah aplikace, zdroje, frontend, přibalené závislosti a ostatní cesty distribuce. Na nezměněných větvích zůstává staré sestavení.

### Inventarizované hlavy PR

| PR | SHA | Základ |
|---|---|---|
| #2030 | 5a900db2c | data/real-tennis-tournament-register |
| #2029 | dd7575120 | data/real-tennis-tournament-register |
| #2028 | 681c0d060 | data/real-tennis-tournament-register |
| #2027 | 1f5da5227 | data/real-tennis-tournament-register |
| #2026 | 1d70cca2b | data/real-tennis-tournament-register |
| #2012 | e92c35398 | data/real-tennis-tournament-register |
| #2011 | 35e1610c4 | data/real-tennis-tournament-register |
| #2010 | a669af280 | data/real-tennis-tournament-register |
| #2009 | 2ca761b1f | data/real-tennis-tournament-register |
| #2008 | be21852ba | data/real-tennis-tournament-register |
| #2007 | 58cb9e727 | data/real-tennis-tournament-register |
| #2003 | 902d0aff7 | data/real-tennis-tournament-register |
| #2002 | 5ba432453 | data/real-tennis-tournament-register |
| #2001 | c36379a9d | data/real-tennis-tournament-register |
| #2000 | f6ce6d860 | data/real-tennis-tournament-register |
| #1999 | 6136af525 | data/real-tennis-tournament-register |
| #1998 | f56c1dad8 | data/real-tennis-tournament-register |
| #1997 | a3451f35f | data/real-tennis-tournament-register |
| #1996 | 14cd6071d | data/real-tennis-tournament-register |
| #1995 | e2d327f00 | data/real-tennis-tournament-register |
| #1994 | 5900bb7f5 | data/real-tennis-tournament-register |
| #1993 | bd526b5a7 | data/real-tennis-tournament-register |
| #1978 | ef0248c80 | data/real-tennis-tournament-register |
| #1977 | 45be11d0d | data/real-tennis-tournament-register |
| #1976 | 69a7e2802 | data/real-tennis-tournament-register |
| #1975 | 9fe02d830 | data/real-tennis-tournament-register |
| #1974 | a80c53ea6 | data/real-tennis-tournament-register |
| #1973 | 5e0976121 | data/real-tennis-tournament-register |
| #1972 | 3a1393bb0 | data/real-tennis-tournament-register |
| #1971 | 93027ce7e | data/real-tennis-tournament-register |
| #1969 | 8dee98ddd | data/real-tennis-tournament-register |
| #1968 | 2fc98f29d | data/real-tennis-tournament-register |
| #1966 | 2cd28e4cd | data/real-tennis-tournament-register |
| #1965 | dc39fe675 | data/real-tennis-tournament-register |
| #1964 | dbf9c045c | data/real-tennis-tournament-register |
| #1963 | bab814eec | data/real-tennis-tournament-register |
| #1962 | 8b6f55cfb | data/real-tennis-tournament-register |
| #1961 | 9597949e3 | data/real-tennis-tournament-register |
| #1919 | c1e8a67fd | buuk |
| #1906 | c11685784 | buuk |
| #1904 | 82325457c | buuk |
| #1903 | 4174cc999 | buuk |
| #1898 | 50824dd4c | buuk |
| #1891 | e9a90f3ed | buuk |

### Vzorek uchovaných výzkumných artefaktů

| Běh | SHA | Bajty | Expirace UTC |
|---|---|---|---|
| 49019717945 | f56c1dad800d | 997509 | 2027-03-12T20:01:52Z |
| 49020017528 | a3451f35f743 | 1016088 | 2027-03-12T20:04:48Z |
| 49018032378 | 58cb9e727d39 | 975422 | 2027-03-12T19:45:10Z |
| 49018901840 | e2d327f00e73 | 1009067 | 2027-03-12T19:53:43Z |
| 49018904954 | bd526b5a70c1 | 985377 | 2027-03-12T19:53:45Z |
| 49018907615 | 5900bb7f5f3a | 998324 | 2027-03-12T19:53:47Z |
| 47408342317 | 14cd6071dce2 | 988695 | 2027-03-04T19:26:36Z |
| 47350685562 | ef0248c805d9 | 1023058 | 2027-03-04T14:07:53Z |
| 47350358917 | 45be11d0d0e2 | 997408 | 2027-03-04T14:06:00Z |
| 47349260889 | 69a7e2802dc6 | 997125 | 2027-03-04T13:59:47Z |
| 46928729630 | a80c53ea669f | 984491 | 2027-03-02T16:47:47Z |
| 46931363957 | 9fe02d830fad | 1011835 | 2027-03-02T17:05:19Z |
| 46931959931 | 3a1393bb040b | 993313 | 2027-03-02T17:09:10Z |
| 46929884356 | 5e0976121894 | 981994 | 2027-03-02T16:55:32Z |
| 46927533342 | 93027ce7ef9b | 961217 | 2027-03-02T16:39:01Z |
| 46932492909 | 2fc98f29dd61 | 1032294 | 2027-03-02T17:13:59Z |
| 46936299339 | 8dee98ddddfd | 1037679 | 2027-03-02T18:10:59Z |
| 46713340429 | dc39fe675ceb | 1043779 | 2027-03-01T18:19:17Z |
| 46711028521 | dbf9c045cede | 1026404 | 2027-03-01T18:07:16Z |
| 46711955872 | 2cd28e4cd829 | 1052081 | 2027-03-01T18:12:08Z |
| 48959697158 | bab814eecb8d | 943148 | 2027-03-12T09:48:33Z |
| 48959858378 | 8b6f55cfb3d9 | 1041582 | 2027-03-12T09:50:21Z |
| 48959863143 | 9597949e303f | 887374 | 2027-03-12T09:50:24Z |
| 46644984643 | c1e8a67fdb71 | 847000 | 2027-03-01T12:19:29Z |

## Seznam akceptací z #2383 při převzetí

| Workflow | Běh | Stav při kontrole |
|---|---|---|
| edition-entry-timing.yml | [51184600324](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184600324) | success |
| prealpha-hybrid-format-browser.yml | [51184600197](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184600197) | success |
| prealpha-fax-native-playability-audit.yml | [51184601197](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184601197) | success |
| test-suite-preflight.yml | [51184599167](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599167) | success |
| manual-pair-browser-diagnostic.yml | [51184599313](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599313) | success |
| cross-run-saved-compare.yml | [51184599138](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599138) | success |
| prealpha-saved-group-edition-browser.yml | [51184599097](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599097) | success |
| saved-branch-export-browser.yml | [51184599062](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599062) | success |
| gen2-internal.yml | [51184598729](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184598729) | success |
| lab-workflows-browser.yml | [51184598950](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184598950) | success |
| prealpha-fax-qualification-geometry.yml | [51184600003](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184600003) | success |
| prealpha-full-simulation-controls-browser.yml | [51184599884](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599884) | success |
| prealpha-native-four-editions-consecutive-weeks.yml | [51184599181](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599181) | success |
| prealpha-full-sim-same-parent-restart-browser.yml | [51184599327](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599327) | success |
| prealpha-saved-player-replay-browser.yml | [51184599874](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599874) | success |
| prealpha-full-sim-real-hybrid-week-browser.yml | [51184599162](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599162) | success |
| gen2-hybrid-platform.yml | [51184599358](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599358) | success |
| prealpha-hybrid-multiround-browser.yml | [51184598524](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184598524) | success |
| prealpha-native-season-api.yml | [51184599142](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599142) | success |
| diagnostic-native-saved-writer-ab.yml | [51184599944](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599944) | in_progress |
| viewer-exact-player-comparison-browser.yml | [51184599860](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599860) | success |
| prealpha-full-simulation-boundary-targets-browser.yml | [51184599220](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599220) | success |
| prealpha-shell-browser.yml | [51184599421](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599421) | success |
| prealpha-native-overlapping-cross-season-signed.yml | [51184599183](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599183) | success |
| saved-v2-acceptance.yml | [51184599288](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599288) | in_progress |
| prealpha-full-sim-week61-save-boundary-browser.yml | [51184599248](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599248) | success |
| viewer-saved-public-roster-browser.yml | [51184599967](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599967) | success |
| prealpha-full-simulation-server-tasks-browser.yml | [51184599735](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599735) | success |
| test-suite-selector-audit.yml | [51184599969](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599969) | success |
| saved-branch-import-preview-browser.yml | [51184599787](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599787) | success |
| prealpha-full-sim-real-hybrid-second-week-browser.yml | [51184600064](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184600064) | success |
| prealpha-fax-reference-preparation.yml | [51184599882](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599882) | in_progress |
| prealpha-native-two-signed-seasons.yml | [51184599829](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51184599829) | success |

## Decisions and overnight session, 22 December 2026

- [DECIDED] 76 editions (75 regular plus Finals) is the new canonical FAX reference; the older 80-edition workload remains separate historical evidence.
- [DECIDED] Preserve complete match history long term. Optimize storage and loading, retaining full replay and sporting evidence. No age-based deletion.
- [DECIDED] Player development, talent, potential, aging, population renewal and equilibrium are a separate calibration stage. Read Master and previous decisions before proposing policy changes. Do not invent target growth or retirement rates.
- [DECIDED] Prioritize shared integration and critical correctness. Verify full FAX seasonal speed using same-runner, same-input comparisons after bounded correctness and memory gates.


### Master cross-check before future calibration

Existing authority (read on #2360, not a new mechanic): Master §5.1–5.2 establishes the historical country/birth-year scope; §9.8 initial world and annual entry cohorts use the same model for age-15 players, with naturally varying population; reference-template minimum 1000 is not a universal population cap or target. §9.9 requires explicit quotas, not silent inference. §11.1 establishes 57 attributes (0–200), distinct actual abilities / fatigue / health and preservation of historical model identity; §11.2 distinguishes potential; §31.9 PAQ-047–050 and PAQ-052 reserve exact soft potential and Early/Standard/Late age curves for calibration. §12 uses birth-week aging, official default automatic retirement at age 46, possible earlier voluntary retirement and eligible comeback before 46; inactive players retain rankings, inactivity alone is not retirement. These are constraints for the future calibration phase, not instructions to hardcode additional guesses. Reconcile against #2256 during documentation integration.

### Overnight runner ledger (night of 22–23 December, CET; NO MERGE)

The isolated common engine tree is `ae7f73098186bfb709db4db2ce9c1b5c27e51ef3` on `verify/gen2-overnight-20261222`: previous joint optimization stack `1ebc28a55fca12b3aa5640feaf2a89804bde5d89` plus audit corrections, rejected-write quota regression, approved RNG default for new native careers, restricted preview. Performance switches remain off by default. Later commits add only diagnostic tools, workflow definitions, and this ledger; no buuk update. Corrected-baseline control is #2388 `f932444adb0aa80e31c272b871f0e6847b1c1861`. Baseline has known unresolved defects; red control results must be compared test-by-test, not accepted either way.

| Run | Scope | Initial status |
|---|---|---|
| [51192451818](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51192451818) | 12 file-disjoint full non-long backend shards, frontend suite/build, real HTTP two-season W52/W61/W80, compiled/Python/experimental modes, coverage proof | frontend passed; backend and long jobs running |
| [51193977542](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51193977542) | corrected baseline identical 12-way file partition (max 6 parallel), coverage; remaining long_season cases on common candidate | running/queued |
| [51194203175](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175) | corrected FAX harness: three 1,040-player jobs described below | running |
| [51193126299](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51193126299) | compiled native parity x64 Linux, ARM64 Linux, Windows; real Chromium managed Viewer; historical 80-Edition structural read-only audit; v2 platform trace | browser and 80 structural audit passed; hybrids underway; initial trace incomplete |
| [51193888591](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51193888591) | retain validated partial traces and diagnostic safe locations | both platforms identical across all 20 completed boundaries; first slot observer contract failed at boundary 20 on both |
| [51194380037](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194380037) | adapt trace to active direct model writer; check actual slot writer calls, exact canonical bytes vs Python, all Saved effect fingerprints, same-platform input and cross-platform layers | queued at launch |

Superseded workflow evidence: [51192325864](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51192325864) rejected invalid runner.temp context before execution; use corrected 51192451818. Initial [51192859512](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51192859512) FAX harness started, but review identified two harness-only bugs (early explicit Restore was fed into a multi-season reporter expecting a Finals admission; ordinal 183 at end of the last configured season cannot have a following season transition). Corrected run 51194203175 separates early Restore telemetry and reserves a further declared season for S2 closure. Do not treat superseded harness failures as engine regressions or combine their benchmark timings. No cancel capability was available; old runners may finish independently. Direct-model trace adaptation addresses deliberately disabled legacy SlotEncoding observer when native model writer is present; 20-prefix equality is **not** full cross-platform proof.

FAX planned gates, not results:

- Same runner paired baseline / common candidate; explicit legacy Gen II weekly RNG for both to isolate implementation speed. 1,040 players, seed 2030001, W14 exact Saved/receipt/state identity and sampled tree RSS below 7800 MiB before full S0+S1 (target ordinal 122, 634 commands, 75 regular, 1 Finals, 5258 matches). No speedup claim if counts, state identity or runner quality differ.
- Candidate experimental switches off/on on same runner, W14 only. No production activation; per-switch attribution still necessary if failures.
- New default logical-week.v2 endurance W14 then through two sporting seasons, S0–S2 (ordinal 183 with next declared season), full no-anchor Replay audit. RNG v2 sporting totals are independent of old RNG totals; do not infer performance from differing workload.
- 0.5-second sampled process tree RSS including descendants, bounded at 8192 MiB; main-process RSS/CPU separately, per-season and per-action Preview/Execute/Save, SQLite/WAL, cold reopen, checkpoint audit and isolated Restore. Partial metrics only if available, no raw career artifacts. Job cap 345 min; pair leg cap 105 min / audited endurance leg cap 220 min. Long jobs may time out on slow hosted runners; incomplete evidence is not acceptance.

At ledger update: #2385 all three workflows green, #2388 all three green, #2387 39 green / four active / one queued; 30/33 supplementary #2383 acceptance checks green, still outstanding 51184599944, 51184599288, 51184599882. Fast CI Final for #2387 not yet concluded. No PR merge, publication, branch deletion, changed rule defaults or final acceptance.

Morning procedure: read run jobs, manifests and aggregate evidence; distinguish construction failure, old-control failure, real shared tree regression, timeout, skipped and sport/RNG differences; verify all collected tests partitioned and inspect remaining long markers. A red result requires diagnosis, not automatic retry. Keep full match history. Do not start population calibration until shared correctness is established. Use direct integration and owner approval only after gates, including the critical #2385 fix. If a distinct review task is appropriate, delegate only a reproducible failure or bounded design question, with exact SHA and no overlapping implementation.

### Additional platform results before handoff

- x64 Linux and ARM64 Linux complete hybrid jobs passed, including repeated local native compilation, Python/native comparison, writer history tests and HTTP internal/RNG audit.
- Windows native compilation and targeted writer checks passed. Its combined hybrid job failed at the final byte-level `_sha(path) == before` assertion of `test_default_weekly_rng_retains_sport_across_two_rollovers_and_nested_forks` (9 tests passed, 1 failed in that last step). Sporting equality through two rollovers/nested Fork/Restore, all three full replay audits, SQLite integrity/foreign-key checks and empty drafts were reached and passed before the file hash mismatch. No claim that the file mismatch is harmless: could be WAL checkpoint, read-path mutation or platform-specific test setup. [51194762065](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194762065) runs the original assertion independently on the isolated RNG candidate `b88dab09e14c7d2a2fd0362f27ed0e99699d26ae` and the shared candidate with DB/WAL/SHM size probes, no weakening or additional data writes. Both queued/running. Investigate before accepting Windows.
- [51194380037](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194380037): both Linux and Windows complete synthetic direct-model captures passed. Cross-platform comparison pending at this observation; do not infer equality solely from individual captures.

- **Platform comparison finished successfully:** 51194380037 all three jobs green; `compared_boundaries=21`, `first_by_layer={}`, no left/right failure. Same diagnostic SHA, fixed Python/dependency versions, native C++ builds, new default RNG, 48-player synthetic career including first match slot. All observed layers equal within this bounded scenario. This resolves the original observer-specific diagnostic failure, not the independent Windows SQLite byte-integrity blocker nor full-season cross-platform proof.
