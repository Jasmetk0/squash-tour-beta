# Ověření webových kontraktů a hranice výběru

Výchozí [inventář #2217](https://github.com/Jasmetk0/squash-tour-beta/blob/88183153d8500db939694cfd4dc533dd6a28a6fd/docs/diagnostics/test_suite22_overnight/inventory/inventory.json.gz)
obsahuje 4 171 případů Vitest. Dvě dvojice mají totožnou cestu i celý název.
Proto porovnáváme i násobnost výskytů a osm změn názvů párujeme v původním
pořadí [Vieweru #2222](https://github.com/Jasmetk0/squash-tour-beta/blob/b70adf19aeb9b18443e69ee55e01bc462af3ac12/docs/diagnostics/test_suite22_overnight/viewer/ordered.json).
Přesné dvojice a dodatky jsou v [retention.json](retention.json), všechny
výsledky v [cases.json.gz](cases.json.gz). Přibyly 4 kontroly Vieweru,
67 případů nástroje pro čtení zdrojových kontraktů a 3 kontroly Admin Diagnostics.
Po mapování nezbyl žádný chybějící výskyt. Obsah a negativní případy hodnotí
samostatná review v #2222, #2227 a #2228. Stejná jména sama o sobě nestačí.

## Tři samostatné místní kombinace

| Běh | Checkout | Stabilní | Celý Vitest | Soubory | Wall s | CPU s | Max RSS KiB |
|---|---|---:|---:|---:|---:|---:|---:|
| full1 | `447e4764` | 254/254 | 4 162/4 175 | 415 | 1 368,394 | 1 050,867 | 794 512 |
| full2 | `3646bb2a` | 254/254 | 4 242/4 245 | 416 | 1 443,799 | 1 098,034 | 754 852 |
| full3 | `105c553f` | 254/254 | 4 245/4 245 | 416 | 1 044,008 | 973,408 | 743 052 |

[Piny včetně lokálních stromů](pins.json) a [měření](runs.json) rozlišují
jednotlivá spuštění. Node 20.20.2 a npm 10.8.2, shodné verze produkce,
konfigurace a zámku závislostí s `buuk@642e2095`. Čas zahrnuje stabilní
sadu a široký běh. Všech 254 stabilních výskytů je také součástí širokého
běhu. Na žádném pinu nebyla odečtena už provedená práce. Z rozdílu časů při
různém zatížení a rozsahu neodvozujeme úsporu.

- V prvním běhu selhalo pět testů bez QueryClient a osm kontrol zastaralých
  předpokladů o zdrojových souborech Vieweru. Selhání byla reprodukována na
  výchozí větvi. Opravy mění jen testy a jejich podpůrné funkce.
- Při druhém běhu chyběl v pracovním adresáři obsah `config/` kvůli řídkému
  checkoutu. Nástroj odmítl dílčí výběr. Dvakrát vypršel limit v RunPage a
  jednou ve WorldLibraryPage. Všechny tři případy prošly mezi 62 testy
  opakovanými samostatně za 18,71 s se stejnými limity. Původní běh zůstává červený.
- Třetí běh spojil #2222, #2227 a #2228 s vypnutým návrhem výběru
  `65dd868393676e8ae5a603f58520acc570e666af`. Kompletní checkout,
  žádný přeskočený případ. Široká část Vitest trvala 972,53 s. Zvlášť prošlo
  všech 131 testů skriptů v Node a sestavení webu za 117,577 s s upozorněním
  na velikost balíčku. Předchozí pokus o měření přes chybějící
  `/usr/bin/time` aplikaci nespustil.

Spusťte `python3 verify.py` v tomto adresáři pro kontrolu uložených soupisů,
hashů, přiřazení a výsledků. Nový checkout potřebuje vlastní běh.

## Co zůstalo mimo aktivní CI

[Experiment](https://github.com/Jasmetk0/squash-tour-beta/tree/65dd868393676e8ae5a603f58520acc570e666af)
prohledává importy, globy i čtení souborů. Nezávislé sondy zachytily vynechání při
nepřímém přístupu ke globálním objektům, procesu a souborovému systému TypeScriptu.
[Poslední dvojice verzí](independent-frontend-4ab6-65dd.json) opravila známá
vynechání. Zkoušky na umělých příkladech nemohou zaručit uzavřenost dynamických
cest v příští změně. [Rozhodnutí při skutečných bězích](decisions.json.gz)
proto evidují i důvod plného spuštění.

[Závěrečný průchod 889 soubory](final4-graph.json) vybral při změně
`compareCodeUnits.ts` 89 testovacích souborů se 123 případy společnými se
stabilní sadou. Pro dvojici App a Layout to bylo 42 souborů a 41 společných
případů, pro klienta API 333 souborů a 254 případů. Jde o možný překryv.
Využití téhož výsledku napříč běhy, SHA či konfiguracemi zůstává zakázané.

Samostatný [Draft #2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229)
řeší chybu zpracování Git diffu a předání výstupu. Nezapíná experiment ani
odpočet stabilní sady. [Čtyři skutečná spuštění na GitHubu](remote.json)
patří výhradně uvedeným pinům #2222, #2227 a #2228. Žádné místní měření
nenahrazuje jejich běh ani ověření #2229.
