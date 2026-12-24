# Generation II – rychlejší Admin u dlouhých kariér

**Draft / HOLD, 24. prosince 2026.** O sloučení rozhoduje Radim.
Základ je společná větev #2406 (#2399 + #2402 + #2403 + #2404). Bez databází, jmen hráčů a lokálních cest.

## Co se mění

| Změna | Přepínač |
|---|---|
| Přehled neobsahuje žádný dokončený turnaj, ani z aktuální sezony. Jen je vypíše a načte je až po otevření. | `SQUASH_GEN2_HISTORY_ON_DEMAND=1` (z #2404) |
| Přehled vynechá starší žebříčky a úplné výsledky příkazů, jen uvede jejich počet. Náhled a provedení rozhodnutí o přihláškách nevrací celý neveřejný seznam přihlášek kariéry. | stejný |
| Stránky uložené historie (žebříček, hráči, výsledky, zápasy, přihlášky) neotevírají při každém kliknutí celou revizi znovu. | `SQUASH_GEN2_SAVED_READER=1` (nový) |
| Stránky Vieweru odpovídá už otevřená kariéra, když drží přesně stejnou uloženou revizi. Jinak se načte jako dřív. | stejný |
| Otevření dokončeného turnaje dekóduje jen jeho zápasy, ne zápasy cizích turnajů ze stejných slotů. | oba předchozí |
| Dokončený turnaj se ověří otiskem svého potvrzeného výsledku místo opakovaného rozboru každé výměny. | `SQUASH_GEN2_SEALED_MATCHES=1` nebo `verify` (nový) |
| Část přehledu o přihláškách, která závisí jen na uloženém stavu, se nepočítá po každém kroku znovu. Odpověď na posun týdne neobsahuje celý žebříček a stavy hráčů, jen jejich počet. | `SQUASH_GEN2_HISTORY_ON_DEMAND=1` |
| Přehled počítá otisk dokončeného, ale ještě neuzavřeného turnaje jednou, ne po každém kroku. | žádný |
| Přehled znovu nedekóduje rozhodnutí o všech minulých Finals. | žádný |
| Vyhledání jednoho potvrzení v archivu dekóduje jen hledané potvrzení, ne všechna před ním. | žádný |

Všechny tři přepínače jsou ve výchozím stavu vypnuté. Formát uložených dat, sportovní výsledky ani RNG se nemění.

Web: vybraný turnaj zůstane po dokončení v aktuální sezoně na stránce, web si ho sám načte. Ostatní
dokončené turnaje jsou v části „Dokončené turnaje“.

## Proč to bylo pomalé

- **Uložená historie.** Každá stránka otevřela celou revizi včetně nového důkazu všech minulých losů
  a Finals. Ten tvořil téměř celý čas (225 z 228 s pod profilerem). Samotné načtení revize trvá pár sekund.
- **Přehled uprostřed sezony.** Okno kariéry drží všechny žebříčky od nejstaršího otevřeného turnaje
  a u formátu přihlášek v1 i rozhodnutí s 85 tisíci přihláškami. Vše se posílalo po každém kroku znovu.
- **Přehled u dlouhé kariéry.** Rozhodnutí o každých minulých Finals se dekódovalo čtyřikrát, asi 0,2 s
  navíc za každou odehranou sezonu.

- **Dokončený turnaj.** Slot je jeden blok se zápasy všech turnajů, které se v něm hrály, asi 0,8 MB na zápas.
  Kvůli jednomu turnaji se přísně rozebíraly i cizí zápasy a znovu se ověřovala každá výměna.
- **Viewer.** Každé kliknutí otevřelo vlastní čtečku a načetlo celou revizi (1–2 s), i když ji Admin měl v paměti.

## Které záruky se mění

Bez přepínačů:

- Projekce živého dokončeného turnaje se použije znovu, jen když se autorita (kromě příznaku potvrzení),
  výsledek i sloty rovnají předchozím. Jakákoli jiná změna ji spočítá znovu.

- Kontrola, zda minulá Finals mají uložené rozhodnutí a los, se ptá ověřeného adresáře klíčů. Obsah
  rozhodnutí se při ní nedekóduje. Úplně se dál ověřuje při otevření, Restore, Forku a auditu.
- Při hledání potvrzení se ostatní řádky dál ověří otiskem SHA-256, ale už se nedekódují.

S `SQUASH_GEN2_SAVED_READER=1`:

- Stránky aktuální uložené revize čte přímo otevřená kariéra, jen když nemá neuložené změny.
- Starší revize se načte s otisky a přísnou validací, ale **bez nového důkazu, že minulé losy a Finals
  plynou z archivních potvrzení**. Ten dál proběhne při otevření kariéry, Restore, Forku a auditu.
  Z takto načtené revize nejde nic obnovit, větvit ani simulovat.
- Načtená starší revize zůstane v paměti pro další stránky, vždy nejvýš jedna. Zahodí ji každý zápis
  do databáze (i z jiného procesu), každá chyba integrity a každý příkaz Adminu včetně Forku.
- Detail zápasu plně ověří jen hledané zápasy, ostatní sloty úseku jen otiskem.
- Seznam turnajů s přihláškami ověří losy a rozhodnutí jen u zobrazené stránky.
- Viewer provede úplný důkaz aktuální revize jednou za běh serveru, ne při každém požadavku. Když je kariéra
  otevřená v Adminu, neprovádí ho vůbec: kariéra minulé losy a Finals dokázala při otevření a další revize
  vznikly jejími vlastními přísnými příkazy. Starší revize se zobrazí za stejných podmínek jako v Adminu.
  Pozdější poškození archivního potvrzení, které stránka sama nečte, Viewer ohlásí až po restartu serveru.
- Viewer ověří losy jen u zobrazených turnajů a zápasové sloty, které nejmenují zobrazený zápas, jen otiskem.

- Viewer čte z otevřené kariéry jen při shodě běhu, větve, HEAD i kořene, bez neuložených změn a dokud do souboru
  nezapsal nikdo jiný. Rozpracovaný stav (Draft) se nikdy neukáže, pak se načte uložená revize.
- Poškození zápasu cizího turnaje ve stejném slotu, který má správný otisk, se ukáže až při otevření onoho turnaje.

S `SQUASH_GEN2_SEALED_MATCHES=1` (nový způsob ověření, **proto samostatný přepínač k rozhodnutí**):

- Při potvrzení turnaje se do kariéry uloží otisk celého výsledku včetně každého bajtu každého zápasu. Stránka
  z uložených zápasů tentýž otisk složí a porovná. Rozbor jednotlivých výměn, časové osy a únavy se už neopakuje.
- Zmrazená část slotu, los, postupy, vítězové, pořadí a body se dál ověřují přísně jako dřív.
- Neodhalí se dvě věci: data, která byla neplatná už při potvrzení a od té doby se nezměnila, a poškození nebo opakovaný
  zápas až za koncem čtení (viz níže). Zobrazený turnaj je i tak správný. Obojí dál odhalí Replay.
- Když se cokoli neshoduje, rozhodne přísné čtení. Výsledky zápasů ve Vieweru se berou ze slotů ověřených otiskem.
- Úsek archivu se čte jen do posledního zápasu, který katalog u turnaje uvádí. Pozdější sloty téhož úseku se při této
  stránce nekontrolují ani otiskem. Když katalog konec určí špatně, výsledek není úplný a rozhodne přísné čtení.
  Viewer skončí, jakmile má všechny zobrazené zápasy.
- Slot, o kterém server už ví, že patří jiným turnajům, se podruhé nečte. Ví to podle otisku obsahu.
- `verify` přečte turnaj oběma způsoby a při rozdílu odmítne. Když nový způsob turnaj sám nesestaví, platí bez hlášení přísný. Hodí se k ověření, ne ke zrychlení.
- Detail zápasu, Replay, audit, Restore, Fork, Save a simulace tento způsob nepoužívají.

S `SQUASH_GEN2_HISTORY_ON_DEMAND=1` platí záruky z #2404, nově i pro aktuální sezonu: poškození
dokončeného turnaje se ukáže při jeho otevření, ne v přehledu.

Replay a audit zůstávají úplné a nezávislé.

## Měření

Cloud, 4 vCPU, 16 GB RAM. Kariéra: konec 3. sezony referenční FAX (228 turnajů, 15 774 zápasů, přihlášky v2).
Před = větev #2406 (`2f56e105`) s `HISTORY_ON_DEMAND`, `ARCHIVE_FACTS` a `FINALS_DIRECT_EVENTS`. Po = tato větev
(`7f2a06f8`) se stejnými přepínači a navíc `SAVED_READER` a `SEALED_MATCHES`. Stejná databáze i stroj, každé kolo nový
server, **pořadí před, po, po, před**. V tabulce jsou všechna kola. Otisky odpovědí souhlasí ve všech kolech, kromě
přehledu, který je záměrně menší. Opakovaný přehled je druhé načtení beze změny kariéry.

| Čtení na konci 3. sezony | Před | Po |
|---|---:|---:|
| Otevření kariéry i s prvním přehledem | 169 / 162 s | 50 / 49 s |
| Opakovaný přehled | 1,08 / 0,95 s, 11,8 MB | 0,06 / 0,05 s, 2,1 MB |
| Uložený žebříček, stránka | 45 / 45 s | 0,10 / 0,10 s |
| Zveřejněné žebříčky | 44 / 49 s | 0,17 / 0,18 s |
| Uložené turnaje | 46 / 50 s | 0,55 / 0,56 s |
| Turnaje s přihláškami | 65 / 63 s | 2,3 / 2,3 s |
| Výsledky jednoho turnaje, první čtení | 308 s / neopakováno | 1,2 / 1,2 s |
| Zápasy téhož turnaje | 323 s / neopakováno | 0,07 / 0,08 s |
| Detail zápasu | 74 s / neopakováno | 0,67 / 0,70 s |
| Hráči / žebříček jednoho hráče | 53 a 55 s / neopakováno | 0,08 a 0,3 s |
| Čtyři dokončené turnaje po jednom, celkem | 27,7 / 29,1 s | 7,7 / 7,7 s (0,9–3,7 s na turnaj) |
| Viewer: hráči | 205 / 218 s | 0,12 / 0,13 s |
| Viewer: žebříček | 197 s / neopakováno | 0,07 / 0,08 s |
| Nejvyšší RAM serveru | 2,0 / 1,9 GiB | 1,5 / 1,5 GiB |

Během obou kol „před“ zároveň chvílemi běžely testy, kola „po“ byla bez zátěže. U rozdílů v desítkách sekund to nic
nemění. Další stránky Vieweru ve verzi „po“: seznam přihlášek 2,3 s, výsledky zápasů turnaje 2,6 s, historie žebříčku 0,44 s,
přihlášky jednoho turnaje 0,29 s. Ve verzi „před“ se kvůli délce neměřily.

Samotné otevření kariéry tato větev nezrychluje, tvoří většinu z 50 s a server při něm neodpovídá.

Přínos jednotlivých kroků u dokončeného turnaje, střídavě v jednom procesu, stejné výsledky:

| Krok | Vzorek | Před | Po |
|---|---|---:|---:|
| Otisk místo rozboru výměn | 8 turnajů | 36,4 s | 21,2 s |
| Čtení jen do posledního zápasu, první turnaj z úseku | 8 turnajů | 40,3 s | 25,0 s |

Vzorky i výchozí stav se liší, procenta se nesčítají.

Krok obsluhy uprostřed 2. sezony (týden 6, přihlášky v1, 85 tisíc přihlášek):

| Část kroku | Před | Po |
|---|---:|---:|
| Náhled | 3,3 s / 22,4 MB | 2,2 s / 1 KB |
| Provedení | 1,8 s / 22,4 MB | 0,8 s |
| Přehled po provedení | 2,6 s / 48,5 MB | 1,6 s / 2,9 MB |
| Uložení | 0,33 s | 0,32 s |
| Přehled po uložení | 2,2 s / 48,6 MB | 1,0 s / 3,0 MB |
| Celý krok | 10,2 s | 5,8 s |

Krok obsluhy na začátku 2. sezony (týdny 9 a 10, přihlášky v1, přepínače jako u rychlé simulace, kód před poslední úpravou `7f2a06f8`, pomalejší běh stroje):

| Čtení nebo krok | Čas |
|---|---:|
| Přehled po kroku i po uložení | 0,28–0,6 s (dříve 0,9–1,3 s) |
| Přehled po posunu týdne | 1,5–1,9 s |
| Rozhodnutí o přihláškách: náhled / provedení | 1,9–2,1 s / 0,7 s |
| Los: náhled / provedení | 1,25 s / 0,02 s |
| Posun týdne: náhled / provedení | 1,2–1,3 s / 0,93 s |
| První přehled po dohrání velkého turnaje, jednou | 2,4 s, při zatíženém stroji až 5,8 s |

Jsou to časy jednotlivých čtení a kroků, ne zrychlení simulace sezony.

## Testy

Prošly lokálně na Linuxu:

- soubory z `pr_critical`, kterých se změna týká (asi 150 souborů, na `1c61f979`);
- na pozdějším kódu cíleně: uzavřené sezony, vyhledávání v archivu, čtečka uložené historie, Viewer, přihlášky,
  historie sportu, společné čtení Adminu, pomocné procesy prohlídky; vybrané z nich i se zapnutými přepínači;
- poškozená data pro `SEALED_MATCHES`: změněná výměna, změněný vítěz, chybějící i zdvojený zápas. Nic z toho se nezobrazí;
- web: 34 testů, `tsc`, sestavení;
- skutečný Chromium na `7f2a06f8` se všemi třemi přepínači: vytvoření a hraní kariéry, portfolio, Working Draft (9 testů).
  Žebříček a odhlášení s prvními dvěma přepínači na `6b46d116`. Celá kampaň (`test_gen2_managed_campaign_browser.py`) s `SAVED_READER` a
  `SEALED_MATCHES` (3 testy);
- `test_gen2_managed_sport_history.py` a test kampaně s `HISTORY_ON_DEMAND=1` neprojdou: hledají dokončený turnaj přímo
  v přehledu, který ho s tímto přepínačem záměrně neobsahuje. Bez něj prošly.

Na GitHubu prošel „Native Gen II Managed Viewer Browser“ na `07de7730`, ověření Windows, Linux, ARM a integrace na `1c61f979`.
Poslední stav je v popisu a u kontrol #2407.

Neověřeno: aplikace pro Windows, úplná regrese, skutečná kariéra s Finals a běžným
turnajem ve stejném slotu (jen test na malých datech) a porovnání stránek Vieweru po Forku a Restore na velké kariéře.

## Nezávislé kontroly

Čtyři kontroly jiným agentem, bez blokujícího nálezu. Opravené nálezy:

- paměť čtečky se uvolní i před Forkem; doplněny testy poškozeného sousedního řádku a chybějícího rozhodnutí;
- otevřená kariéra ručí za uloženou revizi, jen když do souboru nezapsal nikdo jiný;
- fakta vypočtená pro starší revizi se nepoužijí pro jinou;
- **skutečná chyba:** Viewer odmítl turnaj, který měl společný slot s Finals (409). Vlastníci slotu se teď čtou podle struktury
  dat, ne hledáním textu. Opraveno v `8ed27040` i s testem.

Čtvrtá kontrola prošla `8ed27040` a `7f2a06f8`. Nenašla případ, kdy by se zobrazil špatný nebo neúplný turnaj. Podle ní je
zpřesněný popis záruk výše a slot s neznámým tvarem autority teď posoudí přísné čtení. Volitelné zpřísnění, porovnat
ve Vieweru otisk každého zápasu zvlášť, zapracované není.

## Co nepomohlo a co zbývá

- Čtení všech rozhodnutí o přihláškách jednou dávkou seznam turnajů nezrychlilo (stále ~10 s). Pomohlo až čtení po stránkách.
- Jeden zápas má kolem 730 KB JSON a je součástí celého slotu. Proto otevření jednoho dokončeného turnaje trvá
  1–5 s, i když server čte jen potřebné sloty. Nejdéle trvá první turnaj z úseku archivu (až 1,3 GB JSON).
  Zásadní zlepšení chce samostatně uložené zápasy, tedy nový formát.
- Čtení celé starší sezony jedním dotazem (`season_index=`) stále blokuje server asi 130 s. Web je nepoužívá.
- Otevření kariéry (minuty) blokuje server, to řeší jiná část projektu.
- Web přijme portfolio nejvýš s 24 turnaji, takže referenční FAX kariéru zatím celou nezobrazí. Měření proto
  volala přímo rozhraní serveru.
