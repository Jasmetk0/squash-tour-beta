# §31 · Akceptace a 157 otázek PAQ

[Matice](README.md) · [Kód 0cd7334f](https://github.com/Jasmetk0/squash-tour-beta/commit/0cd7334f7c01d7bd09928fc8d9245760233f3aa3) · [Master v90](https://github.com/Jasmetk0/squash-tour-beta/blob/0cd7334f7c01d7bd09928fc8d9245760233f3aa3/SQUASH_ENGINE_MASTER_VISION.md) · [Dřívější audit](https://github.com/Jasmetk0/squash-tour-beta/tree/a550d5ff7073a8bb43c5dffaaefc2755dc1fa6aa/docs/coordination/master_audit)

[Verze losu a dědění hodnot](contracts.md) rozepisují PAQ-093, PAQ-075 a PAQ-072. Při dohledávání PAQ-075 mají přednost přímé záznamy MA-03-0442 až MA-03-0480. Příklad losu ukazuje, proč za jedinou potvrzenou opravu mohou vzniknout dvě technické revize.

**Stav HOLD.** Toto je rejstřík rozhodnutí a závislostí pro kontrolu produktu. [Původních 19 ID akceptace](gates.md) a jejich stav zůstávají beze změny. Ze 318 textových řádků §31 má 276 vazby na 961 různých ID. Zbylých 42 představuje kontext, postup rozhodování, nadpisy tabulek či časové poznámky. Celkem je 1 273 vazeb. Každé ID se v inventuře nadále počítá jednou.

U všech 157 PAQ je zachován původní název a typ. 116 PA0 a 41 PA1 jsou úrovně v Masteru. Produktových otázek je 75, technických 32, obsahových 13, kalibračních 37. Toto rozlišení se nemění podle výsledku testů. PA0 a PA1 nelze zaměňovat za prioritu opravy P0 a P1. Stav rozhodnutí v textu otázky může být upřesněn později. Vazba na dílčí důkaz sama neuzavírá ani otázku, ani akceptaci.

## Co musí uživatel zvládnout v první verzi

[M6409](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6409) aktualizuje časové zařazení dřívějších požadavků. Tabulka zachovává obě části schváleného rozsahu. Při dalším vývoji nepřepisovat termín funkce podle staršího souhrnu [M6228](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6228).

| Zdroj | První pre-alpha | Zachovat pro pozdější verze |
|---|---|---|
| [M6421](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6421) | Seznam branchí, bezpečné přepnutí, vytvoření větve z uloženého bodu a ruční spuštění alternativní simulace v té větvi. | Interaktivní mapa branchí, Compare States mezi různými Runy a hromadné varianty alternativních budoucností s porovnáním. |
| [M6422](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6422) | Běžný explicitní Save, obnova, import Packages a export Runu ve všech třech rozsazích 24.1: úplný archiv, vlastní výběr dat a kompaktní snapshot vybrané uložené branche. | Pokročilý výběrový Save jednotlivých logických částí Working Draftu. |
| [M6423](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6423) | Viditelný postup delší simulace v otevřené aplikaci a možnost ji bezpečně zastavit. | Pokračování a ovládání simulace přes Windows tray. |
| [M6424](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6424) | Běžné vyhledávání a filtry, základní profil hráče s výsledky a historií rankingu. | Pojmenované Saved Views, osobní Admin poznámky, pokročilá správa oblíbených, chytré watchlisty, sledování zemí a seskupované notifikace. |
| [M6425](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6425) | Opakovatelné testovací scénáře nad stejnými autoritativními modely jako Run, spustitelné programově nebo z příkazové řádky. Samostatný zápas přímo v Adminu. | Plná uživatelská rozhraní Match, Tournament a Player Lab a uživatelský přenos scénářů mezi Labem a Runem. |
| [M6426](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6426) | Základní rekordy ze skutečných výsledků, kariérní časová osa ze skutečných zápasů, titulů, rankingů a kariérních událostí, archiv sezon s výsledky, vítězi a konečným rankingem. Zobrazení přizná neúplné pokrytí historie. | Pokročilé rekordové přehledy a historie držitelů, rivality, detailní milníky, automatické souhrny po retirementu, srovnávání sezon a detailní statistiky nebo srovnání zemí. |

### Nejbližší uživatelské zkoušky

| Priorita | Průchod | Co zaznamenat a kde hledat výchozí důkazy |
|---|---|---|
| P0 | Z původního Saved vytvořit větev, pokračovat a přepnout zpět. | Identifikátory a obsah starého bodu se nesmějí změnit. Porovnat [ruční zápas](gates.md#manual) a [historii hráče](players.md#history). |
| P0 | Ze stejného Saved připravit úplný archiv, vlastní výběr a kompaktní snapshot. | [M6428](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6428) požaduje nezávislou obnovu z úplného archivu. U ostatních ověřit výběr, povinné závislosti a oddělení neuloženého Draftu. MA-24-0003, 0005, 0009, 0026–0028, 0031–0033. |
| P0 | Uložit, ukončit, znovu otevřít a přejít do další sezony. | Samostatně [skutečné ATP](gates.md#atp), [FAX](gates.md#fax) a [prázdný Run](gates.md#manual). Nekombinovat výsledky různých verzí. |
| P1 | Z výsledku otevřít oba hráče a dohledat tehdejší pořadí, tituly a první záznam. | Nevymýšlet nuly nebo události před počátkem pokrytí. MA-21-0061–0066, MA-27-0052–0057. Porovnat minulý týden po změně novějšího údaje. |
| P1 | Otevřít dokončenou sezonu po přechodu do nové. | Ověřit výsledky, vítěze a samostatný závěrečný žebříček. Pořadí v novém W1 jej nesmí nahradit. MA-18-0132–0133, MA-27-0219. |
| P1 | U události oddělit skutečný sportovní záznam, výstrahu správce a osobní oznámení. | [M6091](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6091) je otázka minimálního katalogu. Zkontrolovat zmrazený stav k datu, oprávnění a návrat po restartu. MA-25-0100–0108. Pozdější skupinová oznámení nejsou podmínkou této zkoušky. |

### Rozhodnutí, která mění pořadí práce

- [M6413](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6413) je konkrétní zkouška dvou sousedních sezon s osmi konanými Slamy a otevřením třetí. D01 vyžaduje všech 27 sezon ATP 2000–2026. D06 aktualizuje historických 80 edic z [M6200](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6200) na 75 běžných a Finals. W80 v [M6433](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6433) je délka samostatného kalendáře.
- [M6232](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6232) výslovně zachovává [Match Preparation](players.md#preparation) a Financial Level. Odklad prize money nezrušil požadavek na finanční zázemí. Náklady a koeficienty zůstávají mimo tento blok.
- [M6026](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6026) zachovává Official a Closing Ranking. Samostatný Live Ranking může počkat. [M6096](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6096) vyjímá plný Viewer z první verze, ale u dostupné veřejné cesty zůstává ochrana soukromých údajů povinná.
- [M6159](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6159) v kombinaci s [MA-15-0293](entries.md#standings) vyžaduje odlišit skreč od W/O i při rozhodování shody. [M6016](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6016) a [M6161](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6161) vyžadují dohledat první potvrzenou verzi losu a následné potvrzené změny.
- [M6401](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6401) a [M6403](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6403) zůstávají produktovými cíli. Pro první vydání má v dotčených částech přednost [M6426](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6426). Základní časová osa zůstává potřebná i bez podrobného katalogu milníků.

### Co musí dostat přesnější vlastní evidenci

Vazby u [M5903](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5903)–[M5908](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5908) pokrývají konkrétní případy identity, historie a ověřování. Ještě neprokazují společné minimum schémat, zákaz recyklace ID či význam všech chybějících údajů. U [M5995](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5995) oddělit pořadí dědičnosti od seznamu povolených výjimek. U [M6016](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6016) samostatně rozlišit náhled, první v1, každou novější potvrzenou verzi a ochranu dřívějších výsledků. U [M6036](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6036) neudělat ze současného počtu kandidátů schválenou metriku rozmanitosti. [M6070](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6070) a [M6094](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6094) stále potřebují konkrétní sadu regresních případů a matici souběhu čtení a zápisů. Před přidáním nového ID ověřit překryv s platným pravidlem v jiné kapitole.

## Použití rejstříku

```sh
node docs/coordination/master_compliance/lookup.mjs --paq
node docs/coordination/master_compliance/lookup.mjs PAQ-153
node docs/coordination/master_compliance/lookup.mjs M6424
node docs/coordination/master_compliance/lookup.mjs MA-11-0848
```

Dotaz na PAQ vrací přesné znění otázky i odpovědi v Masteru, vybrané navazující řádky, související rozhodnutí a záznamy včetně jejich vlastních revizí. Dotaz na řádek M6421–M6426 odděluje first a later. Pole section31 u MA ukazuje zpětné vazby. Přímé citace v matici jsou nezávislé na tomto rejstříku. [Datový zdroj](sources.json) je v části acceptance.

## Rejstřík PAQ

Číslo je odkaz na zdroj. Počet vazeb v posledním sloupci nepředstavuje počet splněných požadavků. Dále uvedené odkazy zachycují vybrané související řádky. U každé položky platí i obecné upřesnění rozsahu v §31.41.

### 31.3 Rozsah a definice hotové pre-alpha

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-001](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5894) | PA0 · PRODUCT | Hlavní end-to-end průchod? | [M6413](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6413), [M6414](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6414), [M6415](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6415), D01, D06 | 5 |
| [PAQ-002](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5895) | PA0 · PRODUCT | Které moduly musí být skutečně funkční a které smějí být pouze viditelný stub? | [M5876](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5876), [M6424](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6424), [M6425](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6425), [M6426](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6426) | 5 |
| [PAQ-003](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5896) | PA0 · PRODUCT | Jaké operace musí umět částečně sestavený Run bez globálního Start gate? | — | 5 |
| [PAQ-004](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5897) | PA0 · PRODUCT | Pre-alpha dokončena? | [M6413](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6413), [M6414](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6414), [M6415](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6415), [M6428](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6428), [M6433](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6433), D01, D06 | 5 |
| [PAQ-005](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5898) | PA1 · PRODUCT | Akceptační Runy? | [M6413](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6413), [M6414](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6414), [M6415](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6415), D01, D06 | 5 |
| [PAQ-006](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5899) | PA1 · TECH | Referenční velikost a výkon? | [M6432](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6432), [M6433](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6433) | 5 |

### 31.4 Datový model, identity a historická pravda

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-007](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5903) | PA0 · TECH | Jaká je minimální povinná sada entit a polí pro end-to-end simulaci? | — | 5 |
| [PAQ-008](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5904) | PA0 · TECH | Jak se generují, validují a nerecyklují stabilní ID ve všech scopes? | — | 5 |
| [PAQ-009](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5905) | PA0 · TECH | Jak se technicky ukládá časová platnost měnících se pravidel a vztahů? | — | 5 |
| [PAQ-010](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5906) | PA0 · TECH | Jaký jednotný význam mají `null`, `Unknown`, `Unresolved`, `Not applicable` a chybějící hodnota? | — | 5 |
| [PAQ-011](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5907) | PA0 · TECH | Jak se archive/delete pravidla promítnou do referencí a historie? | — | 5 |
| [PAQ-012](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5908) | PA1 · TECH | Jaké minimum provenance musí mít ruční, importovaná, generovaná a simulovaná data? | — | 5 |
| [PAQ-013](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5909) | PA1 · TECH | Jak se bude verzovat schéma dat a migrovat starší pre-alpha uložené stavy? | — | 5 |

### 31.5 Runy, ukládání, branche a návraty

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-014](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5913) | PA0 · PRODUCT | Kde přesně vede hranice mezi Working Draftem a poslední Saved Revision? | — | 5 |
| [PAQ-015](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5914) | PA0 · TECH | Jaké logické balíčky lze uložit odděleně a jak se ověří jejich atomická konzistence? | [M6422](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6422) | 5 |
| [PAQ-016](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5915) | PA0 · PRODUCT | Kdy přesně začne Viewer zobrazovat nově zvolenou Viewer Branch? | — | 5 |
| [PAQ-017](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5916) | PA0 · TECH | Které uložené body smějí založit branch a co přesně snapshot obsahuje? | — | 5 |
| [PAQ-018](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5917) | PA1 · TECH | Které konkrétní rizikové operace musí automaticky vytvořit fork-safe checkpoint? | — | 5 |
| [PAQ-019](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5918) | PA1 · TECH | Jaká je minimální retence Undo/Redo, recovery draftů a dočasných Candidate Branches? | — | 5 |
| [PAQ-020](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5919) | PA1 · PRODUCT | Jak se potvrzuje, zahazuje nebo mění autoritativní kandidátní budoucnost? | [M6421](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6421) | 5 |
| [PAQ-021](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5920) | PA1 · PRODUCT | Minimální Compare States? | [M6421](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6421) | 5 |

### 31.6 Packages, import, export a Setup

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-022](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5924) | PA0 · TECH | Jaké je minimální přesné schéma Package typů včetně nového Player Package? | — | 5 |
| [PAQ-023](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5925) | PA0 · PRODUCT | Jak se v pre-alpha chová partial-scope Package k entitám, které neobsahuje? | — | 5 |
| [PAQ-024](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5926) | PA0 · PRODUCT | Jaké minimální možnosti dostane Admin při chybějící nebo nekompatibilní závislosti? | — | 5 |
| [PAQ-025](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5927) | PA0 · TECH | Jak přesně proběhne opakovaný import stejné verze po lokálních Runových změnách? | — | 4 |
| [PAQ-026](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5928) | PA0 · TECH | Jak se aplikuje selektivní aktualizace na novější Package verzi a její závislosti? | — | 5 |
| [PAQ-027](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5929) | PA0 · PRODUCT | Jaké bezpečné minimum platí pro divergentní historie stejného `package_id` a kanonické slučování entit? | — | 5 |
| [PAQ-028](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5930) | PA1 · TECH | Jaký souborový formát, manifest, checksum a schema version používá export Runu a Packages? | [M6422](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6422), [M6428](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6428) | 5 |
| [PAQ-029](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5931) | PA0 · PRODUCT | Co přesně udělá neúplný Setup při aplikaci do prázdného či rozpracovaného Runu? | — | 5 |

### 31.7 Čas, Simulation Slots a přechody

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-030](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5935) | PA0 · PRODUCT | Jaké je přesné pořadí událostí uvnitř jednoho globálního Simulation Slotu? | — | 5 |
| [PAQ-031](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5936) | PA0 · PRODUCT | Jaké je úplné pořadí operací Week Transitionu? | — | 5 |
| [PAQ-032](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5937) | PA0 · PRODUCT | Jaké je úplné pořadí Season Transitionu a jeho atomického commitu? | — | 5 |
| [PAQ-033](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5938) | PA0 · TECH | Jak se řeší závislé a nezávislé události se stejným slot-start snapshotem? | — | 5 |
| [PAQ-034](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5939) | PA0 · PRODUCT | Jaká je operation-scoped prerequisite matice všech podporovaných simulačních akcí? | — | 5 |
| [PAQ-035](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5940) | PA1 · TECH | Jak se dlouhá úloha pozastaví, bezpečně zastaví, obnoví po restartu a zobrazí v Task Centeru? | — | 5 |
| [PAQ-036](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5941) | PA0 · PRODUCT | Jak se mapují globální Slots, entry/draw okna a denní Match Day Slots? | — | 5 |
| [PAQ-037](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5942) | PA1 · PRODUCT | Jak se pre-alpha zachová na konci posledního weeku W poslední nastavené sezony? | — | 5 |

### 31.8 Hráčský pool, generování a identita

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-038](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5946) | PA0 · CONTENT | Počáteční FAX testovací pool? | [M6199](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6199) | 5 |
| [PAQ-039](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5947) | PA0 · CALIBRATION | Roční country intake? | — | 5 |
| [PAQ-040](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5948) | PA1 · CALIBRATION | Jaké jsou výchozí distribuce narození, výšky, hmotnosti, rukovosti a základních identit? | — | 5 |
| [PAQ-041](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5949) | PA0 · CALIBRATION | Jaký reprodukovatelný výchozí vzorec použije Country Model V1 od populace po profesionální konverzi? | — | 5 |
| [PAQ-042](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5950) | PA0 · PRODUCT | Jak se určí první formální vstup prospecta na Tour a jeho výchozí soutěžní postavení? | [M6260](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6260) | 6 |
| [PAQ-043](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5951) | PA0 · PRODUCT | Která hráčská pole jsou pro pre-alpha povinná a jak se zobrazí shodná jména? | — | 5 |
| [PAQ-044](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5952) | PA1 · PRODUCT | Jak ruční hráč, field-level lock a regenerace ovlivní již existující historii a budoucnost? | — | 5 |

### 31.9 Atributy, potenciál, forma, development a trénink

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-045](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5956) | PA0 · PRODUCT | Jaký přesný atributový katalog bude skutečně aktivní v pre-alpha výpočtech? | — | 5 |
| [PAQ-046](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5957) | PA0 · PRODUCT | Jaká interní číselná škála platí pro atributy a jak se významově odděluje od potenciálu? | — | 5 |
| [PAQ-047](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5958) | PA0 · CALIBRATION | Jaký konkrétní společný profil vah a normalizační vzorec vypočte první OVR `0–200` a jak se později přejde k individuálním profilům? | — | 5 |
| [PAQ-048](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5959) | PA0 · CALIBRATION | Jaká výchozí pravděpodobnostní křivka řídí přibližování k měkkému Potential OVR a extrémně vzácný růst nad něj? | — | 5 |
| [PAQ-049](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5960) | PA0 · CALIBRATION | Jaký minimální týdenní development výpočet mění atributy a z čeho smí čerpat? | — | 5 |
| [PAQ-050](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5961) | PA1 · CALIBRATION | Jaké konkrétní výchozí věkové křivky řídí růst, plateau, decline a možné návraty jednotlivých skupin atributů? | — | 5 |
| [PAQ-051](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5962) | PA0 · PRODUCT | Jaké minimální týdenní tréninkové volby vedle již rozhodnutého Opponent Study a Match-specific Court Training skutečně patří do pre-alpha? | — | 5 |
| [PAQ-052](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5963) | PA0 · CALIBRATION | Jaká je škála, inicializace, zápasová aktualizace a návrat Form k individuálnímu normálu? | — | 5 |
| [PAQ-053](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5964) | PA1 · PRODUCT | Jaký nejmenší vliv herního stylu, gameplanu a znalosti soupeře musí být skutečně aktivní? | — | 5 |

### 31.10 Fatigue, stamina, mentální stav, zdraví a travel

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-054](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5968) | PA0 · CALIBRATION | Jaká škála a časová kontinuita platí pro dlouhodobou Fatigue a recovery mezi rally, zápasy a weeky? | — | 5 |
| [PAQ-055](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5969) | PA0 · CALIBRATION | Jak se při startu zápasu odvodí tři fyzické bary `Explosive / Rally / Match Stamina`? | — | 5 |
| [PAQ-056](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5970) | PA0 · CALIBRATION | Jaké křivky řídí individuální úbytek a obnovu všech tří fyzických barů po každé rally? | — | 5 |
| [PAQ-057](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5971) | PA0 · CALIBRATION | Jak se inicializují a po rally mění `Current Focus` a `Current Confidence`? | — | 5 |
| [PAQ-058](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5972) | PA0 · PRODUCT | Jaký minimální Injury/Illness datový model rozlišuje typ, závažnost, omezení a trvání? | — | 5 |
| [PAQ-059](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5973) | PA0 · CALIBRATION | Co spustí zdravotní přestávku a jak přesně tři minuty ovlivní recovery a Injury State? | — | 5 |
| [PAQ-060](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5974) | PA0 · CALIBRATION | Jak se určí skutečná délka přestávky mezi gamy a její recovery efekt? | — | 5 |
| [PAQ-061](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5975) | PA1 · CALIBRATION | Jaké prahy a účinky mají `Low / Medium / High Travel Load` a jak odeznívají? | — | 5 |
| [PAQ-062](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5976) | PA0 · CALIBRATION | Jak hráč a případně zdravotní pravidlo rozhodnou `nastoupit / W/O / pokračovat / medical timeout / RET`? | — | 5 |

### 31.11 Rally-by-rally Match Engine

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-063](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5980) | PA0 · PRODUCT | Jaké přesné vstupy obsahuje `Rally Setup`? | — | 5 |
| [PAQ-064](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5981) | PA0 · CALIBRATION | Jaká je výchozí přechodová logika mezi pěti stavy kontroly a tlaku? | — | 5 |
| [PAQ-065](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5982) | PA0 · CALIBRATION | Kolik abstraktních skrytých úseků může rally mít a kdy se ukončí? | — | 5 |
| [PAQ-066](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5983) | PA0 · PRODUCT | Které atributy mohou v jednotlivých rally kontextech působit a jak se skládají? | — | 5 |
| [PAQ-067](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5984) | PA0 · PRODUCT | Jaký je minimální katalog terminálních sportovních incidentů první verze? | — | 5 |
| [PAQ-068](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5985) | PA0 · CALIBRATION | Jak se z incidentu a situace rozhodne bod, `No Let`, `Yes Let` nebo `Stroke`? | — | 5 |
| [PAQ-069](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5986) | PA0 · CALIBRATION | Jak velký a jak dlouhý je menší počáteční vliv podání? | — | 5 |
| [PAQ-070](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5987) | PA1 · CALIBRATION | Jak se z průběhu rally odvodí délka a odhad počtu úderů? | — | 5 |
| [PAQ-071](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5988) | PA1 · CALIBRATION | Jak vznikají běžné mezery mezi rally a jiné autoritativní časové události? | — | 5 |
| [PAQ-072](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5989) | PA0 · PRODUCT | Jak se dědí a přepisuje match format od Official defaultu po konkrétní zápas? | — | 5 |
| [PAQ-073](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5990) | PA0 · TECH | Jak se serializuje rally log, krokové návratové body, Auto Play a read-only Replay? | — | 5 |

### 31.12 Tournament model, kalendář a lifecycle

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-074](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5994) | PA0 · TECH | Jaká minimální pole potřebují Competition System, Tour, Category, Series, Edition Plan a Edition? | — | 5 |
| [PAQ-075](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5995) | PA0 · PRODUCT | Jaká je úplná pre-alpha hierarchie dědění a nejbližšího povoleného override? | — | 16 |
| [PAQ-076](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5996) | PA0 · TECH | Které akce materializují Inherited Plan a co se stane při konfliktu během materializace? | — | 5 |
| [PAQ-077](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5997) | PA0 · PRODUCT | Jak se validují a číslují více Editions stejné Series v jedné sezoně ve všech edge cases? | — | 5 |
| [PAQ-078](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5998) | PA0 · PRODUCT | Jaká je minimální úplná přechodová matice hlavního, komponentního a Public Stage lifecycle Edition? | — | 5 |
| [PAQ-079](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L5999) | PA0 · PRODUCT | Jak přesně fungují announcement, update a emergency update vůči Vieweru a hráčské AI? | — | 5 |
| [PAQ-080](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6000) | PA0 · PRODUCT | Jaké přechody pokrývá turnajový mimořádný lifecycle? | [M6277](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6277) | 5 |
| [PAQ-081](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6001) | PA0 · CALIBRATION | Jak Round Schedule přiřadí zápasy do dnů a pořadí s fair-rest prioritou? | — | 5 |
| [PAQ-082](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6002) | PA1 · PRODUCT | Schedule bez přesných hodin a kurtů? | — | 5 |

### 31.13 Přihlášky, kvalifikace, los a náhrady

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-083](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6006) | PA0 · PRODUCT | Entry okna a deadlines? | [M6294](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6294) | 5 |
| [PAQ-084](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6007) | PA0 · TECH | Jak přesně vzniká společný ranking/data snapshot a atomicky zveřejněný entry list? | — | 5 |
| [PAQ-085](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6008) | PA0 · CALIBRATION | Jaký výchozí scoring použije hráčská AI při volbě turnajového portfolia? | — | 5 |
| [PAQ-086](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6009) | PA0 · PRODUCT | Konfliktní přihlášky? | — | 5 |
| [PAQ-087](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6010) | PA1 · CONTENT | Jaké jsou výchozí odečty bodů, délky Disciplinary Zero a časové stupně pozdního odhlášení? | [M6278](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6278), [M6294](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6294) | 5 |
| [PAQ-088](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6011) | PA0 · CONTENT | Jaké konkrétní kapacity, seed counts a BYE pravidla používají první Official Run šablony? | — | 5 |
| [PAQ-089](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6012) | PA0 · PRODUCT | Jaké úplné pořadí a tie-breaky platí pro skupinovou kvalifikaci a LL srovnání? | [M6159](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6159) | 5 |
| [PAQ-090](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6013) | PA0 · PRODUCT | WC/RWC? | [M6308](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6308) | 5 |
| [PAQ-091](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6014) | PA0 · PRODUCT | LL pořadí a původ? | [M6251](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6251), [M6252](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6252) | 5 |
| [PAQ-092](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6015) | PA0 · PRODUCT | Jak se řeší všechny pre-alpha edge cases mezi redraw, seed cascade a direct-slot replacement? | — | 5 |
| [PAQ-093](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6016) | PA0 · PRODUCT | Vytvoří každý potvrzený los nebo jeho potvrzená oprava novou neměnnou `Draw Version`? | [M6161](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6161) | 5 |
| [PAQ-094](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6017) | PA0 · PRODUCT | Jaké ruční draw zásahy smí Admin provést a jak se označí vědomě nestandardní výsledek? | [M6161](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6161) | 5 |

### 31.14 Ranking, body, prize money a disciplína

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-095](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6021) | PA0 · PRODUCT | Best N rozsah a dědění? | — | 5 |
| [PAQ-096](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6022) | PA0 · CONTENT | Jaké úplné bodové tabulky dostanou všechny Ranked kategorie a jejich kvalifikace v první Official sadě? | — | 5 |
| [PAQ-097](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6023) | PA0 · PRODUCT | Jaké je přesné pořadí výpočtu Official snapshotu, expirace, nových bodů a sezonních změn? | — | 5 |
| [PAQ-098](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6024) | PA0 · PRODUCT | Jak se ve všech případech skládá kvalifikační a Main Draw část jediného výsledku? | — | 5 |
| [PAQ-099](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6025) | PA0 · PRODUCT | Minimální PR? | [M6298](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6298), [M6300](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6300), [M6302](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6302) | 5 |
| [PAQ-100](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6026) | PA1 · PRODUCT | Potřebuje pre-alpha samostatný Live Ranking, a pokud ano, jak propadávají body uvnitř weeku? | [M6183](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6183), [M6426](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6426) | 5 |
| [PAQ-101](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6027) | PA1 · PRODUCT | Prize money? | [M6232](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6232), [M6238](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6238) | 3 |
| [PAQ-102](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6028) | PA1 · CONTENT | Disciplinární defaulty? | — | 5 |

### 31.15 Match Reconstruction

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-103](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6032) | PA0 · PRODUCT | Jaký úplný katalog constraints podporuje pre-alpha a které jsou hard versus preferred? | — | 5 |
| [PAQ-104](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6033) | PA0 · PRODUCT | Režimy při vzácných/nenalezených Reconstruction constraints? | — | 4 |
| [PAQ-105](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6034) | PA0 · TECH | Jak funguje přirozené hledání, bezpečný early pruning a podmínka ukončení? | — | 5 |
| [PAQ-106](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6035) | PA0 · PRODUCT | Vynucující Reconstruction režim? | — | 5 |
| [PAQ-107](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6036) | PA1 · CALIBRATION | Jak se měří vzdálenost nejbližšího kandidáta a rozmanitost výsledné sady? | — | 3 |
| [PAQ-108](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6037) | PA1 · CALIBRATION | Jak se přesně počítají a zobrazují `p`, `δ` a `α` a kdy mají dost vzorků? | — | 5 |
| [PAQ-109](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6038) | PA1 · PRODUCT | Co obsahuje kompaktní kandidátní karta, úplný detail a dostupné řazení? | — | 5 |
| [PAQ-110](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6039) | PA0 · PRODUCT | Jak se kandidát po editaci regeneruje, jak dlouho se session drží a co přesně commitne výběr? | — | 5 |

### 31.16 Hráčská AI a rozhodování

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-111](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6043) | PA0 · PRODUCT | Jaká data smí hráčská AI znát? | — | 5 |
| [PAQ-112](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6044) | PA0 · CALIBRATION | Jaký minimální model řídí přihlášky, odhlášky a volbu mezi turnaji? | — | 5 |
| [PAQ-113](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6045) | PA0 · CALIBRATION | Jak AI volí před rally úsilí, gameplan a jejich změnu během skrytého průběhu? | — | 5 |
| [PAQ-114](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6046) | PA0 · CALIBRATION | Jak AI rozhoduje o nástupu, zdravotní přestávce, pokračování a RET? | — | 5 |
| [PAQ-115](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6047) | PA1 · PRODUCT | Jaký minimální tréninkový a recovery choice AI používá, dokud je hluboký trénink odložený? | — | 5 |
| [PAQ-116](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6048) | PA1 · CALIBRATION | Jak vzniká Inactive, dobrovolný retirement a comeback bez pevného časového automatu? | — | 5 |
| [PAQ-117](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6049) | PA0 · TECH | Jak se oddělí reprodukovatelná náhodnost, individuální preference a budoucí zlepšování AI? | — | 5 |
| [PAQ-118](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6050) | PA0 · PRODUCT | Jakou přesnou prioritu má univerzální Admin override vůči AI a automatickým validacím? | — | 5 |

### 31.17 Minimální Admin a Viewer UX

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-119](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6054) | PA0 · PRODUCT | Které konkrétní Admin stránky tvoří minimální pre-alpha navigační strom? | [M6322](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6322), [M6328](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6328), [M6424](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6424) | 5 |
| [PAQ-120](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6055) | PA0 · PRODUCT | Které konkrétní Viewer stránky musí být skutečně funkční? | [M6096](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6096) | 5 |
| [PAQ-121](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6056) | PA1 · PRODUCT | Jaká je úplná minimální mapa Viewer ↔ Admin protějšků a fallbacků? | — | 4 |
| [PAQ-122](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6057) | PA0 · PRODUCT | Jaký společný formulářový kontrakt používají editace, preview, Save/Discard a validační chyby? | — | 5 |
| [PAQ-123](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6058) | PA0 · PRODUCT | Jak se zobrazí neúplná data, `Unresolved` reference a tři úrovně závažnosti? | — | 5 |
| [PAQ-124](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6059) | PA0 · PRODUCT | Jaké minimum musí ukázat draw, zápasový detail, Scores a Replay? | [M6183](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6183) | 5 |
| [PAQ-125](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6060) | PA1 · PRODUCT | Mapa branchí a Historie Runu? | [M6421](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6421) | 5 |
| [PAQ-126](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6061) | PA1 · PRODUCT | Jaké jsou minimální jazykové, zařízení a accessibility cíle? | — | 5 |

### 31.18 Technická integrita, determinismus, testy a výkon

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-127](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6065) | PA0 · PRODUCT | Jaký uživatelsky viditelný determinism contract platí pro pre-alpha? | — | 5 |
| [PAQ-128](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6066) | PA0 · TECH | Jak se odvozují a ukládají seedy pro Run, slot, draw, zápas, rally a batch retry? | — | 5 |
| [PAQ-129](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6067) | PA0 · TECH | Jaká úplná invariant/validation matice chrání všechny kritické entity a operace? | — | 4 |
| [PAQ-130](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6068) | PA0 · TECH | Které operace jsou transakční a jak proběhne rollback při částečném selhání? | — | 5 |
| [PAQ-131](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6069) | PA0 · TECH | Jaké povinné údaje ukládá Audit Log pro ruční, importní a simulační mutace? | — | 5 |
| [PAQ-132](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6070) | PA0 · CALIBRATION | Jaké golden fixtures a statistické testy prokážou sportovní smysluplnost základních modelů? | — | 5 |
| [PAQ-133](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6071) | PA1 · TECH | Jaké výkonové rozpočty platí pro zápas, turnaj, week, sezonu, import a uložení? | [M6432](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6432) | 5 |
| [PAQ-134](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6072) | PA0 · TECH | Jaké recovery, round-trip a corruption testy musí projít před prvním pre-alpha buildem? | [M6422](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6422), [M6428](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6428) | 5 |

### 31.19 Minimální FAX testovací šablona pro akceptační průchod

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-135](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6078) | PA0 · CONTENT | Jaký World dataset zemí, regionů, časových pásem a populační historie je minimálně úplný? | — | 5 |
| [PAQ-136](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6079) | PA0 · CONTENT | Počáteční hráči a ranking? | — | 5 |
| [PAQ-137](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6080) | PA0 · CONTENT | Jaká první hierarchie Competition Systems, Tours a Categories je pro akceptační sezonu autoritativní? | — | 5 |
| [PAQ-138](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6081) | PA0 · CONTENT | Testovací kalendář? | [M6414](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6414), D06 | 6 |
| [PAQ-139](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6082) | PA0 · CONTENT | Jaké šablony formátů, entry, qualification, draw a lifecycle policy budou přiřazené jednotlivým kategoriím? | — | 5 |
| [PAQ-140](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6083) | PA0 · CONTENT | Jaké bodové tabulky, Best N, PR a disciplinární defaulty platí v první testovací sezoně? | — | 5 |
| [PAQ-141](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6084) | PA1 · CONTENT | Speciální soutěže první pre-alpha? | — | 5 |
| [PAQ-142](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6085) | PA0 · CONTENT | Referenční scénáře? | [M6413](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6413), [M6414](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6414), [M6415](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6415), [M6425](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6425) | 5 |

### 31.20 Doplňkové průřezové mechanismy pre-alpha

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-143](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6089) | PA1 · PRODUCT | Jaké minimální chování má změna reprezentované země, pokud nastane v akceptačním Runu? | — | 5 |
| [PAQ-144](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6090) | PA0 · PRODUCT | Jaké historické objekty a stavy musí být dostupné při prohlížení minulého weeku? | [M6424](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6424), [M6426](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6426) | 5 |
| [PAQ-145](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6091) | PA1 · PRODUCT | Jaký minimální katalog World Events a Notification pravidel potřebuje funkční turnajový průchod? | [M6424](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6424) | 6 |
| [PAQ-146](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6092) | PA1 · TECH | Jaké základní H2H a statistiky se musí automaticky dopočítat z autoritativních výsledků? | [M6393](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6393), [M6426](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6426) | 5 |
| [PAQ-147](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6093) | PA1 · PRODUCT | Globální Test Lab? | [M6266](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6266), [M6425](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6425) | 5 |
| [PAQ-148](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6094) | PA1 · TECH | Jaká minimální lock/concurrency matice platí pro souběžné úlohy, Runy a branche? | [M6361](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6361), [M6363](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6363) | 5 |
| [PAQ-149](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6095) | PA1 · PRODUCT | CSV/XLSX staging import? | [M6333](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6333) | 7 |
| [PAQ-150](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6096) | PA0 · PRODUCT | Jaký minimální Viewer reveal/privacy režim zabrání úniku Admin truth, dokud jsou detailní reveal režimy odložené? | — | 5 |

### 31.23 Dodatečně objevené pre-alpha otázky ve verzích 49–52

| PAQ | Úroveň | Otázka | Dále | Vazby |
|---|---|---|---|---:|
| [PAQ-151](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6125) | PA0 · CALIBRATION | Jak se pro první verzi vypočítá dvousložková Experience a její klesající mezní přínos? | — | 5 |
| [PAQ-152](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6126) | PA0 · CALIBRATION | Jak se inicializuje a aktualizuje Match Sharpness `0–100 %` a jaký má minimální výkonový účinek? | — | 5 |
| [PAQ-153](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6127) | PA0 · CALIBRATION | Jak první verze spojí Opponent Study a Match-specific Court Training do jedné Match Preparation `0–100 %` včetně nákladů a přenosu historie? | [M6232](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6232) | 7 |
| [PAQ-154](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6128) | PA1 · CALIBRATION | Jaký první algoritmus vytváří kandidátní historické vývojové cesty a měří jejich realističnost a podobnost? | — | 5 |
| [PAQ-155](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6129) | PA0 · CALIBRATION | Jaké první pravděpodobnosti a křivky řídí jednotný Health Check, aktivaci `At Risk`, skládání omezení, detekci a zotavení? | — | 5 |
| [PAQ-156](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6130) | PA0 · CALIBRATION | Jak se inicializuje a týdně mění Financial Level `0–10` a jaké malé modifikátory a AI prahy používá? | [M6232](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6232) | 5 |
| [PAQ-157](https://github.com/Jasmetk0/squash-tour-beta/blob/9b1623a47dee9ba4704b027d2206407cb098b256/SQUASH_ENGINE_MASTER_VISION.md#L6131) | PA1 · PRODUCT | Jaký výchozí zobrazovaný název a pojmenovací workflow použije počáteční a každá další běžná branch? | — | 5 |
