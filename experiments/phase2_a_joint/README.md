# A · W1, Saved H a společný integrační strom

Nezávislé cílené ověření pro [#2488](https://github.com/Jasmetk0/squash-tour-beta/issues/2488#issuecomment-8231530911) a [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8231432866). Stav **HOLD**. Tento adresář patří pouze do laboratoře A. Větev vychází z `buuk@ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. Společný kandidát zůstává u I. Pro převzetí jsou určeny jen dva samostatné patche testů.

## Složení

Použijte [rekonstrukci I CP-020](https://github.com/Jasmetk0/squash-tour-beta/issues/2488#issuecomment-8231247210) v izolované kopii s historií I1, A, H, W1 a buuk. Dva vstupní testy H jsou v [H CP-007](https://github.com/Jasmetk0/squash-tour-beta/issues/2484#issuecomment-8227880205). Rekonstrukce vytvoří Git trees. Pro ověření obou verzí použijte soukromé čisté worktrees s odpovídajícím obsahem. SHA commitů se mezi rekonstrukcemi liší. Rozhodující jsou úplné otisky stromů.

| Strom | Obsah | Ověření A |
|---|---|---|
| `4d525c7340fb668dc8612d7b87796d6d4d8f361e` | CP-014 před W1 | výroba i čtení starší kariéry |
| `19a9306610f40dbaebf8d6573d5b82e42c23a774` | CP-020, W1 + dva díly klienta H | hlavní cílené běhy |
| `9b67d516db3c0187633a217eb776427492e42bfe` | CP-020 + fork-browser.patch | samostatně sestaveno |
| `0239165f88f6aa7b30fc99b7538a5362fdc90013` | CP-020 + saved-full.patch | samostatně sestaveno |
| `05067b1d4a0e297e8c4d417d98f86f6229ca79df` | CP-020 + oba testy z 2b48a1d8d | skutečný Chromium a Full fast |
| `eb583d077e2b7de6bccdd6b5a617b2e258738fe1` | výše + [samostatný návrh I CP-023](https://github.com/Jasmetk0/squash-tour-beta/issues/2488#issuecomment-8231424247) | pouze staticky v obou pořadích, výběr CI čeká na rozhodnutí |

Všechny společné stromy ponechávají W-safe `083d5f707` a D `6aac0ff4e` mimo skladbu. Pro oba byly samostatně ověřeny disjunktní cesty a použitelnost. Původní W, demografie, novější optimalizace C a experimentální přepínače se nepřenášejí. Ověření přes dočasný index nepřepíná větev a nemění pracovní soubory.

```bash
# lab je absolutní cesta k tomuto adresáři, aktuální adresář je kořen rekonstrukce
bash "$lab/trees.sh"
# volitelně pouze statické ověření s přesným patchem I CP-023
bash "$lab/trees.sh" "$path_to_w52_legacy_patch"
```

## Dva nové testovací patche

Použijte přesně jednou přímo na čistou kopii CP-020. Verze v b812662ac představuje starší alternativu. Použití obou verzí na sebe by zdvojilo změny. Bez zásahu do aplikace či časových limitů.

```bash
git apply --index --whitespace=error "$lab"/fork-browser.patch "$lab"/saved-full.patch
git diff --cached --check
git write-tree
```

* `fork-browser.patch` hlídá viditelných devět řádků, kladné celočíselné počty výměn a přesný součet. Před opravou se čekalo na přesný text celého odstavce. ATP k počtu zápasů doplňuje i výměny.
* `saved-full.patch` ověřuje načtení právě jedné dokončené edice z katalogu při odloženém načítání. Porovnává katalog s detailem, identitu Run a Branch, vybranou revizi, verzi draftu, checkpoint i Tour. Před opravou čistý fast skončil na chybějícím klíči syntetické edice. Při HISTORY_ON_DEMAND=0 původní test prošel.

## Reprodukce na Linuxu

CPython 3.12.14 s projektovým lockem, GCC 14.2, Node 24.19.0, Chromium 151.0.7922.173. Čisté prostředí bez zděděných přepínačů G2 a SQUASH_GEN2. HTTP testy používají loopback. Na hlavním stromu CP-020 proběhly následující kontroly.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_NATIVE=0
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
python -m pytest -o addopts= -q -ra --tb=short tests/experiment_gen2/test_gen2_intake*.py
python -m pytest -o addopts= -q -ra --tb=short tests/api/test_gen2_admin_failed_start.py tests/api/test_atp_w52_activation.py tests/domain/test_atp_fallback_occupancy.py tests/experiment_gen2/test_entry_draw_snapshot.py tests/api/test_gen2_template_opening_finals.py tests/api/test_gen2_managed_sport_history.py -k 'not test_w52_opening_feeds'
python -m pytest -o addopts= -q -ra --tb=short tests/api/test_gen2_viewer_scores_http_v3.py
npm --prefix web ci --ignore-scripts --no-audit --no-fund
npm --prefix web run build
npm --prefix web test -- --maxWorkers=2 src/pages/gen2/ManagedClosedEditionRequests.test.tsx src/pages/gen2/ManagedSavedSport.test.tsx src/pages/gen2/ManagedTourCareer.test.tsx src/pages/gen2/ManagedClosedSeasons.test.tsx src/pages/gen2/ManagedPortableArchives.test.tsx src/api/gen2ManagedArchives.copy.test.ts src/pages/gen2/ManagedATPLuckyLosers.test.tsx src/api/gen2ManagedW52.test.ts
```

Na projekci s oběma testovacími opravami byl použit tentýž build klienta. Při samostatné reprodukci lze znovu sestavit shodné web/src. Na této kopii byl znovu sestaven i ověřen lokální nativní modul.

```bash
CHROME_BIN=/usr/bin/chromium SQUASH_MANAGED_BROWSER=1 SQUASH_MANAGED_SEASON=0 python -m pytest -o addopts= -q -ra --tb=short tests/api/test_gen2_managed_browser.py::test_managed_admin_browser_qualification_main_and_published_ranking
SQUASH_GEN2_NATIVE=1 SQUASH_GEN2_PROFILE=fast python -m pytest -o addopts= -q -ra --tb=short tests/api/test_gen2_managed_saved_seats.py
```

| Výběr | Výsledek | Čas |
|---|---|---|
| W1, včetně 113 týdenních přechodů bez zápasů a samostatného krátkého Q/Main | 33/33 | 106,32 s |
| H (24), aktivace, Admin, draw, occupancy, Finals | 71/71, dvě dlouhé varianty mimo výběr | 177,11 s |
| Viewer v3 s archivními výsledky, poškozenou kopií a Restore | 1/1 | 54,44 s |
| Vitest | 322/322 v osmi souborech | 10,87 s |
| Chromium W4/W5 včetně Fork a Restore s finálním patchem | 1/1 | 67,03 s |
| Full fast s finálním patchem, odpojený zdroj, nový import, pět revizí, obě čtečky | 1/1 | 70,27 s |

Část funkčních kontrol běžela souběžně. Časy slouží pro rozpočet, nelze z nich vyvozovat změnu výkonu. Vite ohlásil balík nad 500 kB. Při druhém výběru pytest zaznamenáno 272 upozornění SQLAlchemy.

## Přenositelnost a Compact

```bash
# OLD a NEW jsou dvě čisté kopie z prvních dvou řádků tabulky, NEW má sestavený modul
bash "$lab/verify.sh" "$OLD" "$NEW"
# samostatný reproduktor z kořene buuk, OLD nebo NEW
PYTHONPATH=src:. python "$lab/compact.py"
```

`verify.sh` vyžaduje původní otisky stromů. Ověření pracuje v dočasném adresáři s nově vytvořenými daty. U staršího enginu využívá z nového stromu jen testovací ovladače. Výsledky jsou v [protokolu](transfers.txt). Z výstupu je vypuštěn jen první řádek s lokální dočasnou cestou.

* W4 s plánem. Starší i nová kariéra, Full W1, Full po W2, Custom potomka po Fork a Restore, Compact rodiče po běžném W2. Dvě konfigurace nové čtečky provedly 16 importů. Ověřeny kořeny včetně původního opomenutí ve staré kariéře, zkrácení závislosti u Custom, nová báze Compact a pokračování, Replay bez kotvy a historie W1/W2 bez budoucích hráčů či vymyšleného Turn Pro. Nativní verify neprokazuje využití sdílených událostí CP-023 Portable.
* Starší čtečka odmítla validaci i import všech čtyř nových archivů s plánem před zahájením zápisu. Ověřena shoda obsahu zdroje, archivu i cílového adresáře. W52 a W61 bez plánu naopak prošly z nového do starého enginu v obou verzích RNG včetně Replay. Otevření importované kopie přepíná SQLite z DELETE na WAL. Kontrolují se všechny logické záznamy i fyzická data mimo režim žurnálu a počítadla SQLite.
* [Samostatná chyba Compact](https://github.com/Jasmetk0/squash-tour-beta/issues/2483#issuecomment-8231427015) má reprodukci ve v2 bez plánu. Na všech třech stromech stejné dva úspěchy a tři chyby, očekávaný výstup reproduktoru na těchto pinech má exit 1. Po budoucí opravě je možné i výslovné odmítnutí nepodporované varianty před vydáním archivu. To se eviduje odděleně od skutečného přenosu. Náprava patří vlastníkovi Portable. Do vyřešení použít pro dotčené pozice Full či Custom.

Běhy nezahrnují celoherní akceptaci, dlouhé W52 Replay, volume, FULL128, studený start S2W1, FAX/K-27 ani Windows. Žádné zapnutí profilů v produktu, schválení změny výběru CI nebo merge.
