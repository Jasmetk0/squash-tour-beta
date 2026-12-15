# Test Suite 2.2 • inventář a rozhodnutí o pokrytí

Výchozí stav je `buuk@642e209574408af660c8c44713e6e6133812aad9`.
Tento audit nemění žádný aktivní spouštěč, sportovní pravidlo, simulaci,
release gate ani produkční data. Jeho nástroje slouží k dohledání kontraktu.
Rozhodnutí o změně běžné akceptace patří vlastníkovi.

## Rozšířená kontrola relevance

Pro rozhodnutí o zachování testů použij [rozbor zdrojového kódu](inventory/SOURCE_REVIEW.md).
Obsahuje 1 465 modulů, pomocných souborů a spouštěčů, 60 workflow a samostatný
rozbor 49 jednotlivých případů Gen II. U 792 souborů a 34 workflow mění první
klasifikaci. Původní inventář a všechna jeho měření jsou zachovaná.
Žádný ze tří skutečných migračních scénářů není ve výchozí sadě 5 159 kritických
testů. Ověření těchto scénářů v příslušných akceptacích je proto dál potřebné.

## Kde hledat důkaz

| Otázka | Podklad | Hranice důkazu |
|---|---|---|
| Který test, generace, produkční větev, fixture, marker a příkaz | [Inventář](inventory/README.md) a [komprimovaný graf](inventory/inventory.json.gz) | 2 577 cest. V prvním průchodu kontrola 191 modulů včetně 50 nejnákladnějších a všech 60 workflow. Nepřímo odvozenou roli je třeba před odebráním případu ověřit v kódu. |
| Co se spustilo na #2192 a co se opakuje | [Výchozí měření](baseline/README.md), [přímé výskyty](baseline/overlap-direct.json) a [spouštěče](baseline/triggers.jsonl) | 23 úspěšných workflow. Příkaz bez výpisu všech případů je označen zvlášť. |
| Která historie a migrace vyžaduje Gen I | [Saved v2, L2 a L5](legacy/README.md) a [69 případů v šesti modulech](legacy/contracts.json) | W6 a tři dlouhé kalendáře mají odlišné role. Ověření nového runtime dosud nenahrazuje starý formát. |
| Co může vynechat změněný browser skript | [Browser workflow](browser/README.md) a [graf pomocných skriptů](browser/browser.json) | 29 workflow včetně šesti stávajících hybridních selektorů. Statický zásah do spouštěče nedokládá provedení v prohlížeči. |
| Která hypotéza selhala při záměně vstupu | [Nezávislé review](independent-review/README.md) a [index](independent-review/index.json) | Zvlášť jsou uvedené skutečné běhy, záměrné poruchy na soukromých kopiích, historická data a statická kontrola. |
| Jaké PR a kontroly přesně prověřit | [Snímek GitHubu](baseline/input-checks.json) | 15. prosince 2026 v 02:11:58–02:12:09 UTC. Současný základ PR se může lišit od rodiče testovaného checkoutu. |

### Součet času

Na #2192 trvala [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552)
25:13, nejdelší shard 18:15. Všech 23 úspěšných workflow spotřebovalo
43 699 s práce 90 jobů (728,32 runner-minuty). Čekání jobů se časově překrývá.
Účetní spotřeba není známá. Samotné zachování ruční Full Test Suite, ručně
spuštěná diagnostika ani úspěšný Draft s přeskočenou akceptací netvoří úsporu.

### Rozsah a pravidla auditu

Na obou cestách pytestu jsme našli 7 899 uzlů v 813 modulech. Výchozí
kolekce přes `testpaths` obsahuje 7 859 uzlů, z toho 5 159 kritických.
Mimo ni zůstalo 40 případů v `tools/tests`, včetně 17 označených jako
kritické. Vitest uvedl dalších 4 171 případů ve 415 souborech. Samostatně
evidujeme 29 případů Node, čtyři metody unittest zjištěné pouze kolekcí
a 235 souborů podpory nebo spouštěcích skriptů.

Klasifikace A–F se překrývá. Ze souborů pytestu má roli A (Gen II) sedm,
B (sdílené jádro) 701, C (kompatibilita) 537, D (migrace a obnova) 355,
E (rozšířená akceptace) 60 a F (diagnostika) 193. Z 89 pytest modulů se
slovem `native` v názvu spadá do A pouze jeden. Souhrn typu A zahrnuje
49 případů, z toho 34 v běžné kritické matici. Přímý vztah k L2 je třeba
zkontrolovat i v L5 a v importéru.

**Kategorie G zůstává bez schváleného vyřazení.** U devíti skupin podobných
těl testů se nepotvrdila úplná zastupitelnost. Ze šesti výslovně
prověřovaných modulů se opakuje 69 ID, z toho 41 má nejméně dva doložené
výskyty v logu nebo přímém výstupu pytestu. Odlišný preflight, platforma,
uzamčení závislostí, kalendář i samostatná povinnost release gate brání
převzetí výsledku. Pro 97 případů s možnou dynamickou vazbou inventář
zachovává nejistotu. Shoda názvu nebo otisku těla nestačí.

Nevypínat W52, W61 ani W80. Samotný digest test není závislostí dlouhého
scénáře, ale smíšená změna #2192 skutečně zasáhla společné produkční cesty.
Z užšího experimentu na 118 integracích nevyplynul ani jeden bezpečný
historický zásah. Odhad ušetřených runner-minut je proto nula.

### Stav souvisejících PR

* #2177 a #2191 zůstávaly otevřené. Kontroly dokumentace necertifikují
  spuštění runtime. #2192 je sloučený jako výchozí základ. Výjimka u jeho
  CodeScene se nepřenáší na další změny. Na samotném `buuk` byl Sonar červený.
* #2189 má úspěšný původní backend a neúspěšný CodeScene. #2194 cílí na
  větev #2189. Integraci ani jednu z těchto větví audit nemění.
* #2190, #2193 a #2195 jsou Drafty. Výsledky Fast CI platí pro testovaný
  checkout, včetně staršího základu u #2190. Pro všechny tři se musí
  samostatně vyhodnotit zbývající dlouhá akceptace. Změnu projekce v #2195
  původní Saved v2 filtr nepokryje. Samostatné ruční spuštění je zapotřebí
  i při úspěšné Fast CI.

## Navazující kandidáti

U každého návrhu ověřit jeho aktuální hlavu, skutečný integrační checkout
a stav povinných kontrol. Žádné PR zde není schváleno ke sloučení.

* [#2216](https://github.com/Jasmetk0/squash-tour-beta/pull/2216) doplňuje
  objevení Earth případů a přepočítává váhy celých modulů.
* [#2219](https://github.com/Jasmetk0/squash-tour-beta/pull/2219) používá
  soukromé kopie skutečných FIFA reportů. Při kombinaci s #2216 znovu změřit
  změněné moduly včetně přípravy.
* [#2221](https://github.com/Jasmetk0/squash-tour-beta/pull/2221) přidává
  párovou kontrolu Gen I a L5. Po uložení S2W2 a restartu je přehled
  dokončených sezon v L5 prázdný, přestože hranice první sezony je uložená.
  Ověřit čtení archivované historie před jakýmkoli přesunem odpovědnosti.

Pro opakování začněte [příkazy inventáře](inventory/README.md#reading-the-evidence).
Podklady neobsahují databáze kariér. Veřejná distribuce ani produktová
zákonná způsobilost nejsou předmětem interního ověření.
