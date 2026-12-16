# Viewer a nezávislost testů domácí obrazovky

**Rozhodnutí k revizi.** Aktualizovat přímé testy dvou modulů bez zásahu do produkce nebo způsobu výběru. Zachovat samostatné akceptace s reálným prohlížečem, databází a restartem. Testy níže používají React Router a řízené odpovědi HTTP klienta. Nemohou potvrdit dostupnost API, generaci úložiště ani prokázat integraci Gen II.

Základ je `642e209574408af660c8c44713e6e6133812aad9`. Změny testů končí na `fa3a86d31589129e22894a0418c7a2503ff979d0`. [Pořadí a identity](ordered.json) ověřují zachování všech 196 názvů v Module 17 ve stejném pořadí. Soubor Phase 1A na tomto pinu je po bajtech shodný s nezávisle zkontrolovanou verzí `6034281d4f96abd309cdf533faabf92d23313bed`. [Rozpis podle kontraktů](legacy-review/contracts.json), [původní a nové scénáře](legacy-review/matrix.json) a [rozbor jednotlivých změn](legacy-review/README.md) pokrývají 60 původně průchozích, 24 opravených a čtyři doplněné případy. Tři izolovaná pozorování pro vlastníka Vieweru zůstávají otevřená.

## Co se změnilo na Home

Na původním pinu průchod hlavičky předcházel ověření aktivní větve. Kontrola čekající na hlavičku mohla vyžadovat načtení historie příliš brzy. Nový test podrží odpověď oficiálního kontextu a po dobu čekání vyžaduje nulu volání všech tří čteček. Po uvolnění vyžaduje skutečný panel s ověřenými poli, každý dotaz na kontext se správným Product Run, právě jedno načtení každého ze tří zdrojů pod správným ID, žádné čtení ze sedmi starých rozhraní a správné odkazy. Rozdílné ID Product Run a SimulationRun odhalí záměnu.

`vi.clearAllMocks()` ponechával jednorázové odpovědi připravené i pro další test. Po původní Home byly ve frontě odpovědi pro všech sedm zakázaných čtení. Ve dvou izolovaných bězích po sobě následovaly Home a kontrolní test se zcela jinou očekávanou odpovědí. Na `fe60f0be2648a3f6cb7feb18bdb339de4e206486` kontrola selhala, na výsledném pinu obě položky prošly. Nevyužité odpovědi jsme odstranili. Zákazy volání zůstávají.

## Měření a kontroly

| Lokální pozorování | Výsledek | Wall s | CPU s | Maximum RSS KiB |
| --- | --- | ---: | ---: | ---: |
| Module 17 na základu | 195 z 196 | 75,132 | 57,791 | 592 920 |
| První oprava čekání `df64731965` | 196 z 196 | 70,917 | 54,508 | 652 180 |
| Phase 1A na základu | 60 z 84 | 47,507 | 27,610 | 667 532 |
| Opravená Phase 1A samostatně | 88 z 88 | 50,348 | 37,870 | 563 888 |
| Oba moduly na výsledném pinu | 284 z 284 | 110,811 | 86,542 | 657 064 |
| Sestavení aplikace na výsledném pinu | kód 0 | 110,512 | 85,666 | 1 305 496 |

[První páry](home17-results.json) a [všech 15 navazujících běhů](home17-final-results.json) obsahují piny, otisky souborů, záměrné odchylky, skutečně provedené případy, čas a blokové operace. První oprava ještě propouštěla cizí kontext i chybějící ověřený panel. Na konci izolovaně selhalo přesně sedm odpovídajících kontrol při záměně kontextu, ztrátě panelu, předčasném čtení, použití nesprávného Run pro Finals, vynechání historie, chybném odkazu a druhém načtení. Čistý případ po obnovení prošel. Žádná z těchto detekcí nevznikla vypršením času. Záměrné závady byly jen v dočasných checkoutech.

Samostatnou statickou kontrolu Phase 1A lze sledovat v [první revizi](viewer-qa-22785482a.json) a [následné revizi](viewer-final-qa.json). [Záznam závad](legacy-review/faults.json) rozlišuje záměrné chyby od tří pozorování na nezměněném produktu. Vlastník má prověřit souběh stejných ID různých objektů, dvoupísmenný kód země a Home bez vazby SimulationRun. Dosažitelnost kolize na skutečné uložené kariéře zůstává neověřená.

## Reprodukce

Node 20.20.2, npm 10.8.2, lockfile `343a70d812ac13d05aa368cb5b66c08f8eb33397b809133fd5304a97ecdf1442`, jeden pracovní proces, sdílený hostitel. Měřil se uplynulý čas dětského procesu, součet uživatelského a systémového času a největší procesní RSS. Různý počet a obsah případů i řízené čekání vylučují závěr o úspoře runner-minut.

~~~sh
cd web
npm ci --ignore-scripts --no-audit --no-fund
npm run test -- src/App.module17.test.tsx src/App.viewerPhase1A.test.tsx --maxWorkers=1
npm run build
~~~

Platí všechny původní timeouty, samostatné brány a požadavky na interní i externí vydání. Testovací data jsou syntetická. Žádné rozšíření distribučních oprávnění ani nová závislost.

[Závěrečná nezávislá revize](independent-viewer-fa3a86d3.json) přepočítala otisk každé záměrně změněné verze a ověřila jednotlivé výsledky přímo v záznamech Vitest. Sedm změn na Home se provádělo jednotlivě. Dvě dřívější skupiny čtyř a sedmi závad v Phase 1A byly vložené vždy společně, takže z nich nelze vyvozovat samostatnou citlivost na každou dílčí odchylku.

## Následná kontrola odkazů

Na předchozím pinu `d2fe9105ae2b2c945a78b75b2d46374c2228e350` prošlo v [běhu 49449760108](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49449760108/job/152220082150) 254 stabilních a 284 přímo změněných případů a sestavení aplikace. CodeScene označil složitost testu Home. Na `a5ae6d2e59d1286eec58618e0bfe167a4fe16437` se pět původních řádků kontroly odkazů přesunulo do samostatné funkce volané na stejném místě. [Přímým vložením zpět](link-check.json) vzniká po bajtech původní měřený modul. Lokálně byl znovu proveden právě dotčený případ. Ostatních 195 položek odfiltrovaných tímto cíleným příkazem se do výsledku nezapočítává. Vzdálená kontrola musí pokrýt obě celé sady na aktuálním pinu.
