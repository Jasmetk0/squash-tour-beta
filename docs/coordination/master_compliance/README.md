# Squash Engine · pracovní matice Masteru v90

[Evidence #2479](https://github.com/Jasmetk0/squash-tour-beta/issues/2479) · [Předání #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476) · [Nová kontrola §3, §4 a §7](review.md) · [Registr autorit](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/source_registry.md) · [Původní audit](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/README.md)

**6 147 různých ID ze starší inventury.** Z toho 1 001 má kontrolu v jedenácti komentářích #2479 a dalších 916 má [statickou kontrolu](review.md) na [9b1623a4](https://github.com/Jasmetk0/squash-tour-beta/commit/9b1623a47dee9ba4704b027d2206407cb098b256). Na [670d411e](https://github.com/Jasmetk0/squash-tour-beta/commit/670d411e6b2c225ba69e86a44f9604d2f5f3254a) přibylo [471 kontrol profilů a rozhraní](profiles.md). Na stejné revizi následovalo [484 kontrol režimů a času](time.md). Na [ddfd9ecb](https://github.com/Jasmetk0/squash-tour-beta/commit/ddfd9ecb11cba60af08c111d0280031d7c277f27) přibylo [186 kontrol zápasů a rekonstrukce](matches.md). Následovalo [259 kontrol simulace](simulation.md) na stejné revizi. Na stejné revizi nyní přibylo [328 kontrol turnajů a kategorií](tournaments.md), [336 kontrol přihlášek a losů](entries.md) a [130 kontrol kariér, financí a disciplíny](career.md). Na [0cd7334f](https://github.com/Jasmetk0/squash-tour-beta/commit/0cd7334f7c01d7bd09928fc8d9245760233f3aa3) přibylo [919 kontrol hráčů, vývoje a AI](players.md). Na téže revizi navazuje [93 kontrol rozsahu](scope.md), [162 kontrol zemí a popularity](countries.md), [542 kontrol generování hráčů](generation.md), [169 kontrol predikcí](forecast.md), [132 kontrol zvláštních soutěží](championships.md) a [19 kontrol akceptace](gates.md). **Všech 6 147 původních ID má novější záznam.** Hodnocení na různých revizích nelze sčítat jako ověření jednoho kandidáta. U 541 položek měl historický kandidát stav UNDECIDED, u 9 SUPERSEDED. Zbývajících 5 597 tvořilo tehdejší účinnou množinu.

Pokrýváme dosud přidělená ID. [Původní rozpis](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_index.md) má úplný rozklad jen u osmi kapitol. Jeden řádek může obsahovat více povinností. Míru splnění celého Masteru z těchto počtů nelze odvodit. Tato větev nemění produkt, uložené kariéry, schválené specifikace ani žádný společný kandidát.

## Akceptace první pre-alphy

[Otevřené okruhy §30](questions.md) spojují všech 69 OQ s existujícími požadavky. U každého tématu je třeba oddělit odložené podrobnosti od platného rozhodnutí.

[Souhrny a pracovní pravidla](summaries.md) propojují 411 bodů §28 a 88 bodů §29 s 1 611 různými MA-ID. Obsahují i rozdíly v termínech pro Saved Views, historii, rekonstrukci, pozastavení a výběrový Save.

[Verze losu a dědění hodnot](contracts.md) rozepisují PAQ-093, PAQ-075 a PAQ-072. Při dohledávání PAQ-075 mají přednost přímé záznamy MA-03-0442 až MA-03-0480. Příklad losu ukazuje, proč za jedinou potvrzenou opravu mohou vzniknout dvě technické revize.

[Rejstřík všech 157 PAQ a rozsah obou etap](acceptance.md) propojuje 276 z 318 textových řádků §31 s existujícími ID. Zbývajících 42 tvoří kontext a metodika včetně historických součtů. Rozlišuje dřívější požadavky a jejich novější termín podle §31.41. Pro stav implementace je rozhodující konkrétní záznam s revizí a jeho omezeními. Rejstřík nepřidává duplicitní produktová ID ani akceptační PASS.

## Jak dohledat konkrétní požadavek

V kořeni tohoto checkoutu lze v Node.js bez instalace balíčků spustit

```sh
node docs/coordination/master_compliance/lookup.mjs
node docs/coordination/master_compliance/lookup.mjs MA-15-0293
node docs/coordination/master_compliance/lookup.mjs MA-15-0177
node docs/coordination/master_compliance/lookup.mjs MA-16-0021
node docs/coordination/master_compliance/lookup.mjs MA-17-0247
node docs/coordination/master_compliance/lookup.mjs MA-17-0285
node docs/coordination/master_compliance/lookup.mjs MA-06-0185
node docs/coordination/master_compliance/lookup.mjs MA-10-0166
node docs/coordination/master_compliance/lookup.mjs MA-07-0088
node docs/coordination/master_compliance/lookup.mjs MA-25-0139
node docs/coordination/master_compliance/lookup.mjs MA-09-0009
node docs/coordination/master_compliance/lookup.mjs M1987
node docs/coordination/master_compliance/lookup.mjs M4539
node docs/coordination/master_compliance/lookup.mjs PAQ-153
node docs/coordination/master_compliance/lookup.mjs M6424
node docs/coordination/master_compliance/lookup.mjs --paq
node docs/coordination/master_compliance/lookup.mjs S28.191
node docs/coordination/master_compliance/lookup.mjs S29.19
node docs/coordination/master_compliance/lookup.mjs --summaries
node docs/coordination/master_compliance/lookup.mjs OQ-037
node docs/coordination/master_compliance/lookup.mjs --oq
node docs/coordination/master_compliance/lookup.mjs --gaps
```

První příkaz ověří blob Masteru, řádky a součty. Dotaz na ID vypíše doslovný zdroj včetně URL, původní řádek s klíči k důkazům a novější stanovisko, pokud existuje. Přepínač --gaps vrátí čísla řádků bez přímého odkazu v poli source. Vynechá prázdné řádky, nadpisy a vodorovné oddělovače. Zahrnuje záhlaví tabulek, historii, souhrny a možné aliasy. Nulový počet mezer nezaručuje úplný rozklad. Před přidáním ID vždy hledat stejnou povinnost jinde.

Dotaz M následovaný číslem vrací doslovný řádek v90, přímé citace (direct) a ručně vybrané související položky (related). Například M4539 vede na kolizi názvů při importu v §3. Samostatné zdroje Q2188 a D09 nezakládají přímý odkaz na stejná čísla řádků jiné revize. Související ID nepřepisují původní citace ani počty.

**Co zbývá rozlišit.** Z 1 554 řádků bez přímé citace je 38 v §4, §18 a §21–25. Pro všech 38 je k dispozici první vazba na existující položky v sources.json. Jde i o záhlaví, ne vždy o samostatná pravidla. Ze zbylých řádků je 144 v preambuli a 1 372 v §28–36. Z toho 292 řádků §31 zůstává bez přímé citace v source i po vytvoření samostatného rejstříku akceptace. Ověřit podmínky uvnitř jednotlivých vět a návaznost na shrnutí §28. Rozlišit také historické záznamy, otevřené parametry a zrušená pravidla.

- **Autorita.** [AGENTS.md](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/AGENTS.md), novější výslovná rozhodnutí vlastníka a [Master v90](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md) mají přednost před stavem programu. #2466 je oddělený návrh. #2475 není automaticky součástí tohoto kandidáta. Rozhodnutí, směry, odklady a otevřené otázky zůstávají oddělené. [sources.json](sources.json) uchovává revize, registr D01–D09 a přesné externí řádky Q2188 a D09. M s číslem v poznámkách označuje řádek v90.
- **Řádek.** label je stručný popis. source odkazuje na doslovné znění. Čárka nebo lomítko odděluje různé řádky, pomlčka rozsah včetně krajů. auditLine ukazuje na kapitolu v [a550d5ff](https://github.com/Jasmetk0/squash-tour-beta/commit/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa). oldC je hodnocení [ae7f7309](https://github.com/Jasmetk0/squash-tour-beta/commit/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3). review = null znamená bez nové kontroly. Číselný ref odkazuje na příslušný komentář #2479 a jeho vlastní legendu, kde je i priorita. Při ref = review se key čte v [review.md](review.md). Pro ref = profiles platí [profiles.md](profiles.md), pro ref = time [time.md](time.md) a pro ref = matches [matches.md](matches.md). Pro ref = simulation platí [simulation.md](simulation.md), pro tournaments [tournaments.md](tournaments.md), pro entries [entries.md](entries.md), pro career [career.md](career.md), pro players [players.md](players.md) a u zbývajících textových ref podle stejného jména souboru v úvodu.
- **Nové stavy.** I-b označuje implementaci v popsaném omezeném rozsahu, P částečnou, N chybějící v dané cestě, X rozpor, S nahrazený požadavek, U nerozhodnuto a ? nedostatek důkazů. stock-only má důkazy jen pro starší cestu, C-only pouze pro historický audit. Přípony Tour, Manual a stock omezují závěr na danou implementaci. genericManagedUI = N se týká obecné interaktivní operace, přesto mohou existovat dílčí datové mechanismy. Žádné nové označení VERIFIED. P0 znamená nejprve prověřit shodu historie nebo překážku vydání, P1 běžný tok a P2 následné rozšíření. PO vyžaduje rozhodnutí pouze před závislou prací.
- **Opravy citací.** U 205 položek je původní odkaz v oldSource. Osm prázdných cílů se týkalo MA-13-0233, MA-25-0068, MA-25-0116 a MA-27-0076 až 0080. Upřesněno bylo i pořadí dalších předvoleb oznámení. Zbývající změny doplňují kontext včetně M4031/4032/4037, M4612–4621 a M4663. U 28 položek druhého bloku je doplněn kontext §10 a §27, včetně odkazů na již evidované ovladače Runů, logo Vieweru, vyhledávání a zvonek. Šest položek §6 má doplněné záhlaví časového postupu nebo rozsah kapitoly. U tří položek §16 a §17 přibyl kontext W/O a pravděpodobnostních výstupů. U dalších 18 položek §17 jsou doplněna záhlaví, související omezení a novější rozhodnutí zejména z §27. U dalších 44 položek §13–15 a §19–20 přibyl kontext, příklady a vazby mezi pravidly. U 53 položek §11 jde o záhlaví tabulek, společný úvod, podmínky připravenosti na podání, zdravotní výjimky a potenciál. U dalších 28 položek z §1, §5, §9, §22 a §26 je doplněna autorita, rozsah pravidla nebo záhlaví. Doplňková citace nerozšiřuje automaticky důkaz implementace.
- **Novější kandidát.** [Rozdíl k 670d411e](https://github.com/Jasmetk0/squash-tour-beta/compare/9b1623a47dee9ba4704b027d2206407cb098b256...670d411e6b2c225ba69e86a44f9604d2f5f3254a) obsahuje tři commity. Na novějším stromu byly beze změny nalezeny celé úseky původního runtime_l5.py L2294–2352 a L2375–2410 a l5store.py L747–771 a L819–826. Závěry FORK a RESTORE o identitě a samostatném checkpointu tím zůstávají relevantní. Změny práce s transakcemi a rezervací názvů při importu potřebují samostatnou kontrolu. Bez plošného přenosu hodnocení.

## Přehled po kapitolách

Sloupec Kontroly počítá neprázdné review včetně otevřených otázek. Odkaz na čísle kapitoly vede k původním modulům, testům a historickým závěrům. Odkaz na počtu ID vede k pracovním datům.

| § | Oblast | ID | Kontroly | Bez přímé citace (řádky) |
|---|---|---:|---:|---:|
| [0](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_00.md) | Preambule | 0 | 0 | 144 |
| [1](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_01.md) | Hlavní vize a rozsah produktu | [93](rows/01.jsonl) | 93 | 0 |
| [2](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_02.md) | Viewer a Admin mód | [218](rows/02.jsonl) | 218 | 0 |
| [3](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_03.md) | Run model | [480](rows/03.jsonl) | 480 | 0 |
| [4](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_04.md) | Packages a jejich skládání | [368](rows/04.jsonl) | 368 | 8 |
| [5](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_05.md) | Země, populace a generování talentu | [150](rows/05.jsonl) | 150 | 0 |
| [6](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_06.md) | Čas, sezony a aktuální bod historie | [266](rows/06.jsonl) | 266 | 0 |
| [7](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_07.md) | Branch a checkpoint model | [349](rows/07.jsonl) | 349 | 0 |
| [8](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_08.md) | Ukládání a ochrana neuložené práce | [87](rows/08.jsonl) | 87 | 0 |
| [9](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_09.md) | Generování hráčů | [542](rows/09.jsonl) | 542 | 0 |
| [10](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_10.md) | Hráčský profil a identita | [273](rows/10.jsonl) | 273 | 0 |
| [11](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_11.md) | Schopnosti, potenciál, vývoj a hráčská AI | [919](rows/11.jsonl) | 919 | 0 |
| [12](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_12.md) | Věk, stárnutí a retirement | [45](rows/12.jsonl) | 45 | 0 |
| [13](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_13.md) | Turnaje, identity a kalendář | [251](rows/13.jsonl) | 251 | 0 |
| [14](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_14.md) | Turnajové kategorie a sezonní pravidla | [77](rows/14.jsonl) | 77 | 0 |
| [15](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_15.md) | Přihlášky, kvalifikace a losy | [336](rows/15.jsonl) | 336 | 0 |
| [16](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_16.md) | Formát a výsledek zápasu | [130](rows/16.jsonl) | 130 | 0 |
| [17](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_17.md) | Simulační model a rozsahy simulace | [315](rows/17.jsonl) | 315 | 0 |
| [18](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_18.md) | Rankingy | [148](rows/18.jsonl) | 148 | 10 |
| [19](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_19.md) | Prize money a finance | [65](rows/19.jsonl) | 65 | 0 |
| [20](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_20.md) | Disciplína a doping | [20](rows/20.jsonl) | 20 | 0 |
| [21](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_21.md) | Statistiky, H2H, historie a ocenění | [73](rows/21.jsonl) | 73 | 2 |
| [22](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_22.md) | Predikce | [169](rows/22.jsonl) | 169 | 0 |
| [23](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_23.md) | Viewer navigace a stránky | [106](rows/23.jsonl) | 106 | 8 |
| [24](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_24.md) | Export, import a přenositelnost | [68](rows/24.jsonl) | 68 | 5 |
| [25](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_25.md) | Audit, bezpečné mutace a validace | [148](rows/25.jsonl) | 148 | 5 |
| [26](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_26.md) | Velké samostatné soutěže | [132](rows/26.jsonl) | 132 | 0 |
| [27](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_27.md) | Design a UX | [288](rows/27.jsonl) | 288 | 0 |
| [28](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_28.md) | Přehled nyní pevně rozhodnutých základů | 0 | 0 | 413 |
| [29](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_29.md) | Prozatímní pracovní pravidla | 0 | 0 | 89 |
| [30](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_30.md) | Hlavní otevřené a odložené otázky | [12](rows/30.jsonl) | 12 | 70 |
| [31](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_31.md) | Rozhodovací brána první pre-alpha verze | [19](rows/31.jsonl) | 19 | 292 |
| [32](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_32.md) | Procentuální audit stavu specifikace | 0 | 0 | 92 |
| [33](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_33.md) | Zásady pro další rozhodování | 0 | 0 | 16 |
| [34](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_34.md) | Definice produktu jednou větou | 0 | 0 | 1 |
| [35](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_35.md) | Ověřený stav implementace | 0 | 0 | 384 |
| [36](https://github.com/Jasmetk0/squash-tour-beta/blob/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit/chapter_36.md) | AI-Assisted Development / Development Operating Model | 0 | 0 | 22 |

## Nejbližší regresní kontroly

1. [Skreč a shoda dvou hráčů](entries.md#standings) má připravenou izolovanou zkoušku pro Python. Ověřit před změnou sdíleného vyhodnocení skupin. [Způsobilost LL po RET](entries.md#ll) porovnat mezi dvěma cestami nad stejným Saved.
2. [Historie oznámení](tournaments.md#public) vyžaduje rozlišení již oznámeného turnaje a dosud nezveřejněné listiny. [Inactive](career.md#inactive) a [finanční zázemí](career.md#finance) vyžadují návaznost na týdenní stav i dobové záznamy. Bez kalibrace.
3. [Bonus za předchozí game](players.md#form), [chybějící přenos energie](players.md#carry) a [převod 57 atributů](players.md#project) vyžadují dohodu o verzích společných vstupů a Replay před implementací.
4. [Narozeniny W1](generation.md#open), [zámky mimo Keep](generation.md#keep), [CSV bez povinného náhledu](countries.md#import) a [způsobilost náhradníků](championships.md#reserves) ověřit na oddělených kopiích.

## Další postup

1. Rozdělit složené povinnosti v §13 a §15, zejména číslování edic M5340 a přerušení M5544 až M5552. Ověřit oznámení edic, skutkový základ Replay a předzápasového srovnání, výběr nezávislé skupiny a správný stav po zastavení simulace. V §21 zůstal bez přímé citace rozsah a úvod výčtu. V §4 zůstalo osm kontextových řádků včetně hlaviček a úvodu k rozdělení Series a Calendar. Porovnat dílčí požadavky s §31 a doložit i mezery uvnitř již citovaných vět.
2. S koordinátorem historie před změnou sdílených modulů vyjasnit MA-07-0055/0057/0088. U dlouhé kariéry ověřit obnovu po restartu, střídání větví, časově správné statistiky a nulové čtení budoucnosti ve Vieweru.
3. Po dokončení rozkladu připravovat malé samostatné produktové větve. Schválený záměr mírného dlouhodobého růstu aktivní populace je podklad pro budoucí kalibrační etapu. Bez nové míry růstu, změny atributů, hráčského rozvoje nebo demografie.
