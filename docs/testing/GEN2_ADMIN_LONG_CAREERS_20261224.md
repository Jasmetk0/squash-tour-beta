# Generation II – rychlejší Admin u dlouhých kariér

**Draft / HOLD, 24. prosince 2026.** O sloučení rozhoduje Radim.
Základ je společná větev #2406 (#2399 + #2402 + #2403 + #2404). Bez databází, jmen hráčů a lokálních cest.

## Co se mění

| Změna | Přepínač |
|---|---|
| Přehled neobsahuje žádný dokončený turnaj, ani z aktuální sezony. Jen je vypíše a načte je až po otevření. | `SQUASH_GEN2_HISTORY_ON_DEMAND=1` (z #2404) |
| Přehled vynechá starší žebříčky a úplné výsledky příkazů, jen uvede jejich počet. Náhled a provedení rozhodnutí o přihláškách nevrací celý neveřejný seznam přihlášek kariéry. | stejný |
| Stránky uložené historie (žebříček, hráči, výsledky, zápasy, přihlášky) neotevírají při každém kliknutí celou revizi znovu. | `SQUASH_GEN2_SAVED_READER=1` (nový) |
| Přehled znovu nedekóduje rozhodnutí o všech minulých Finals. | žádný |
| Vyhledání jednoho potvrzení v archivu dekóduje jen hledané potvrzení, ne všechna před ním. | žádný |

Oba přepínače jsou ve výchozím stavu vypnuté. Formát uložených dat, sportovní výsledky ani RNG se nemění.

Web: vybraný turnaj zůstane po dokončení v aktuální sezoně na stránce, web si ho sám načte. Ostatní
dokončené turnaje jsou v části „Dokončené turnaje“.

## Proč to bylo pomalé

- **Uložená historie.** Každá stránka otevřela celou revizi včetně nového důkazu všech minulých losů
  a Finals. Ten tvořil téměř celý čas (225 z 228 s pod profilerem). Samotné načtení revize trvá pár sekund.
- **Přehled uprostřed sezony.** Okno kariéry drží všechny žebříčky od nejstaršího otevřeného turnaje
  a u formátu přihlášek v1 i rozhodnutí s 85 tisíci přihláškami. Vše se posílalo po každém kroku znovu.
- **Přehled u dlouhé kariéry.** Rozhodnutí o každých minulých Finals se dekódovalo čtyřikrát, asi 0,2 s
  navíc za každou odehranou sezonu.

## Které záruky se mění

Bez přepínačů:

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

S `SQUASH_GEN2_HISTORY_ON_DEMAND=1` platí záruky z #2404, nově i pro aktuální sezonu: poškození
dokončeného turnaje se ukáže při jeho otevření, ne v přehledu.

Replay a audit zůstávají úplné a nezávislé.

## Měření

Cloud, 4 vCPU, 16 GB RAM. Kariéra: konec 3. sezony referenční FAX (228 turnajů, 15 774 zápasů, přihlášky v2).
Před = větev #2406, po = tato větev s oběma přepínači. Stejná databáze, stejný stroj, jeden běh na hodnotu,
**bez opakování v opačném pořadí**; při části měření zároveň běžely testy. U stránek uložené historie
souhlasil otisk odpovědi před a po.

| Čtení na konci 3. sezony | Před | Po |
|---|---:|---:|
| První přehled po otevření | ~116 s | 0,6–1,1 s |
| Opakovaný přehled | 0,99 s / 11,8 MB | 0,26 s / 6,1 MB |
| Uložený žebříček, stránka | 42 s | 0,08 s |
| Zveřejněné žebříčky | 43 s | 0,14 s |
| Uložené turnaje | 48 s | 0,45 s |
| Výsledky jednoho turnaje, první / další čtení | neměřeno | 3,4 s / 0,06 s |
| Detail zápasu | 15,5 s (mezistav s přepínačem) | 1,6 s |
| Turnaje s přihláškami | 9,5 s (mezistav s přepínačem) | 2,1 s |
| Starší revize, první / další stránka | neměřeno přes HTTP | 6,3 s / 0,06–0,5 s |
| Šest dokončených turnajů po jednom, celkem | 36,6 s (mezistav s přepínačem) | 23,5 s (0,8–7,4 s na turnaj) |

Viewer na stejné kariéře, otevřené v Adminu (před = první stav této větve s přepínačem, stejné otisky odpovědí):

| Čtení Vieweru | Před | Po |
|---|---:|---:|
| První stránka hráčů po uložení | 43 s (při prvním pokusu přes 110 s) | 1,0 s |
| Hráči, žebříček, další čtení | 1,6 s | 1,4 s |
| Seznam turnajů s přihláškami | 14,2 s | 4,0 s |
| Přihlášky jednoho turnaje | 8,6 s | 1,7 s |
| Výsledky zápasů jednoho turnaje | 33,8 s | 9,8 s |

Krok obsluhy uprostřed 2. sezony (týden 6, přihlášky v1, 85 tisíc přihlášek):

| Část kroku | Před | Po |
|---|---:|---:|
| Náhled | 3,3 s / 22,4 MB | 2,2 s / 1 KB |
| Provedení | 1,8 s / 22,4 MB | 0,8 s |
| Přehled po provedení | 2,6 s / 48,5 MB | 1,6 s / 2,9 MB |
| Uložení | 0,33 s | 0,32 s |
| Přehled po uložení | 2,2 s / 48,6 MB | 1,0 s / 3,0 MB |
| Celý krok | 10,2 s | 5,8 s |

Jsou to časy jednotlivých čtení a kroků, ne zrychlení simulace sezony.

## Testy

Prošly lokálně na Linuxu: čtečka uložené historie, historie sportu s přepínačem i bez něj, přihlášky, Viewer,
seznamy přihlášek, starší sezony, společné čtení Adminu, Finals a vyhledávání v archivu; web (34 testů, `tsc`,
sestavení). Skutečný Chromium se zapnutými přepínači: vytvoření a hraní kariéry, žebříček, odhlášení, portfolio
a Working Draft. S vypnutými přepínači v prohlížeči žebříček a odhlášení.

Neověřeno: aplikace pro Windows, `test_gen2_managed_campaign_browser.py`, úplná regrese a GitHub workflow této větve.

## Nezávislá kontrola

Jedna kontrola jiným agentem nad `dfe1e1fc`, bez blokujícího nálezu. Opraveno: paměť čtečky se uvolní i před Forkem;
doplněny testy změn bez přepínače (poškozený sousední řádek, chybějící rozhodnutí, náhradní úplné dekódování).
Odmítnutá stránka (neznámý turnaj, stránka za koncem) už čtečku nezahazuje.

## Co nepomohlo a co zbývá

- Čtení všech rozhodnutí o přihláškách jednou dávkou seznam turnajů nezrychlilo (stále ~10 s). Pomohlo až čtení po stránkách.
- Jeden zápas má kolem 730 KB JSON a je součástí celého slotu. Proto otevření jednoho dokončeného turnaje trvá
  1–7 s, i když server čte jen potřebné sloty. Zásadní zlepšení chce samostatně uložené zápasy, tedy nový formát.
- Čtení celé starší sezony jedním dotazem (`season_index=`) stále blokuje server asi 130 s. Web je nepoužívá.
- Otevření kariéry (minuty) blokuje server, to řeší jiná část projektu.
- Web přijme portfolio nejvýš s 24 turnaji, takže referenční FAX kariéru zatím celou nezobrazí. Měření proto
  volala přímo rozhraní serveru.
